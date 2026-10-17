# P4P Water Leak Localisation

P4P is a research prototype for locating leaks in a reduced water-distribution
network. It combines a Hazen-Williams hydraulic model, a finite-difference
sensitivity matrix, and regularised inverse solvers.

The current network topology is backed by public Porirua/Wellington Water GIS
assets. Demands, pressure sensors, leak events, boundary behaviour, and several
pipe attributes remain modelled assumptions. Results must not be represented as
field-validated or operational predictions.

## Current research question

Given a fixed set of hypothetical pressure sensors, how accurately can OLS,
Ridge, LASSO, and regional refinement identify the node or local region affected
by one or two simulated leaks under measurement and demand uncertainty?

The canonical dataset is:

`data/current/titahi_bay_gloaming_hill_n45_sensors12/`

Primary outcomes are top-k hit rate, nearest-leak graph distance, geographic
distance, and uncertainty intervals. Exact-node accuracy is secondary because
the current sensitivity matrices are strongly underdetermined and correlated.

## Setup

Use CPython 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

`requirements.txt` defines supported minimum versions.
`requirements-lock.txt` records the environment used for the current benchmark.

## Canonical benchmark

```powershell
python scripts/run_canonical_benchmark.py
```

The default run selects regularisation on a disjoint validation seed, then uses
three test seeds and 100 trials for each combination of one/two leaks and 0%,
1%, and 5% relative measurement noise. Outputs are written to
`results/current/titahi_bay_gloaming_hill_n45_sensors12/canonical_benchmark/`.

## Focused research analyses

```powershell
python scripts/run_research_analysis_suite.py `
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json `
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks `
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis
```

This includes identifiability, solver, regularisation, topology, refinement,
sensor-placement, demand-uncertainty, and error-map analyses.

## Nonlinear refinement benchmark

```powershell
python scripts/run_nonlinear_refinement_benchmark.py
```

This generates measurements with full nonlinear hydraulic solves, uses Ridge to
shortlist five candidate nodes, and compares linear residual refinement with
bounded nonlinear hydraulic optimisation. The truth model now perturbs demands
and pipe roughness independently of the inference model, includes an absolute
sensor-noise floor and common pressure drift, and bootstraps whole random seeds.

## Optuna tuning with held-out testing

```powershell
python scripts/run_optuna_tuning.py
```

The default study holds the shortlist at eight nodes and tunes Ridge
regularisation, nonlinear solve budget, pressure-bias fitting, leak-count
complexity, and Ridge-informed reranking. It fits both one- and two-leak
hypotheses without receiving the true count, then evaluates the selected
configuration once on five disjoint held-out seeds. Study history is persisted
to SQLite so interrupted studies can resume.

## Stacked reranker

```powershell
python scripts/run_stacked_reranker_benchmark.py
```

This compares regularised logistic, shrinkage-LDA, distance-weighted k-NN, and
random-forest leak-count classifiers, selecting the method and threshold on
calibration seeds before evaluating the selected model on untouched test seeds.
Candidate ranking uses Ridge rankings, linear residuals, and nonlinear hydraulic
fits. The expanded default uses eight training, six calibration, and ten test
seeds, with seed-grouped cross-fitting and auditable out-of-fold probabilities.
It generates maximum-recall top-ten candidate fits for subsequent `k=5/8/10`
shortlist analysis without overwriting the historical `stacked_reranker/` run.
The current default test seeds (`15001`--`15010`) are disjoint from all earlier
exploratory test seeds.

Exploratory method and shortlist analyses can be run with:

```powershell
python scripts/run_leak_count_model_comparison.py
python scripts/run_shortlist_recall_analysis.py
```

Calibrate the adaptive `k=8` to `k=10` expansion policy on development seeds,
then evaluate that frozen policy after generating a new maximum-`k` holdout:

```powershell
python scripts/run_adaptive_shortlist_benchmark.py
python scripts/run_adaptive_shortlist_holdout.py
```

The development policy reaches 95.6% shortlist recall with 40.76 expected
candidate fits, compared with 50.49 for fixed `k=10`. This is a simulated staged
cost from complete candidate tables, not a measured end-to-end runtime saving.
On a frozen 600-case confirmation, it used 40.36 expected fits but achieved
93.0% recall, below the 95% target; the current adaptive rule is therefore a
promising cost-control result rather than a validated operating policy.

The conservative v2 policy uses a seed-bootstrap lower confidence bound for
threshold selection plus Ridge-boundary, pair-correlation, and second-leak
stability features. On 600 new `17001`--`17010` cases it achieved 96.3% recall
with 42.09 expected fits, meeting the 95% target while saving 17.1% relative to
fixed `k=10`. The incremental fitting path is implemented, but its end-to-end
wall-clock saving has not yet been benchmarked.

## Linear-model limitations benchmark

```powershell
python scripts/run_linear_limitations_benchmark.py
```

This benchmark directly tests when the finite-difference linearisation stops
matching full hydraulic responses. It sweeps leak magnitude, demand and pipe
roughness uncertainty, and a connected pipe-removal topology change; measures
two-leak superposition error; and compares linear and nonlinear fits while
supplying the true leak support and count. A separate seed-disjoint study tests
sensor dropout, isolated outliers, common calibration drift, and out-of-
distribution operating regimes. Ridge is compared with Huber-Ridge and a
non-negative graph-fused LASSO fitted by ADMM. Correctness probabilities are
calibrated on separate clean seeds and evaluated under every test condition.

Outputs are written under
`results/current/titahi_bay_gloaming_hill_n45_sensors12/linear_limitations/`.

## Repository layout

- `forward-model-refined/`: hydraulic network, solver, and sensitivity model.
- `inverse-model/`: inverse solvers, metrics, and candidate refinement.
- `scripts/research_pipeline/`: reusable experiment and reporting code.
- `data/current/`: active GIS-backed research datasets.
- `results/current/`: active generated evidence and figures.
- `docs/`: methodology, provenance, assumptions, and limitations.
- `tests/`: fast unit/regression tests.

See [docs/research_pipeline.md](docs/research_pipeline.md) for the detailed
analysis workflow and [docs/COMPLETE_DOCUMENTATION.md](docs/COMPLETE_DOCUMENTATION.md)
for model assumptions and limitations.
