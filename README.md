# Leak detection in water networks

[![CI](https://github.com/spar473/leak-detection-in-water-networks/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/spar473/leak-detection-in-water-networks/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)

Inverse modelling to estimate leak locations and magnitudes in water
distribution networks, from a handful of pressure sensors.

![The study network at three levels of detail: the 770-node Parent network built from public GIS, the 179-node Exact reduction and the 45-node Map approximation, with 12 pressure sensors and 9 leak sites marked](report_figures/out/f03_networks.png)

**Status:** completed Part IV honours project, University of Auckland, 2026.

## In one minute

A leak changes pressures across a network, but only a few points are measured.
This project asks how well those sparse pressure changes can say *where* a leak
is and *how large* it is. It builds a steady-state hydraulic model of a
GIS-informed network, computes how each candidate leak would move each sensor,
and inverts that relationship with linear and nonlinear estimators. Controlled
synthetic studies then vary the network representation, the number of
candidate sites, leak size, noise and the sensor layout.

Everything here is synthetic evidence on an uncalibrated model. It supports
comparisons between methods under controlled conditions; it is not a
field-validated or operational leak detector.

## Problem and method

```text
public GIS network and demand assumptions
-> steady-state Hazen-Williams hydraulic solve
-> finite-difference leak-to-sensor sensitivity matrix A
-> synthetic leak x and sensor residual y = A x + noise
-> linear (nearest signature, regularised solvers) or nonlinear one-sparse estimation
-> localisation, coverage, inspection burden, magnitude error and cost
```

The problem is underdetermined: there are far fewer sensors than candidate leak
sites, and many columns of `A` are nearly parallel. A small residual therefore
does not by itself mean that the right site was found, so the primary measures
are Top-k accuracy, distance-based hits, coverage and the pipe length an
inspector would have to walk.

### Selected results

All values below are recomputed from retained result tables by the figure
package and checked in [`report_figures/out/figure_values.csv`](report_figures/out/figure_values.csv)
(102 matches, 0 mismatches).

| Finding | Value |
| --- | --- |
| Exact network reduction (770 → 179 nodes): maximum head difference from Parent | 2.6 × 10⁻¹⁸ m |
| Map approximation (45 nodes): maximum head difference from Parent | 0.382 m |
| Speed-up of the Exact reduction over Parent, 40 forward solves | 76× |
| Top-1 accuracy as the candidate pool grows from 9 to 178 sites, nearest signature | 54.2% → 28.8% (−25.5 pp, 95% CI −37.8 to −13.3) |
| Same, nonlinear one-sparse | 53.9% → 34.9% (−19.1 pp, 95% CI −28.7 to −10.0) |
| Noiseless recovery across leak sizes (81 trials), nearest signature vs nonlinear one-sparse | 62/81 vs 81/81 |
| Agreement with EPANET 2.2 on the 45-node network: normalised head MAE | 0.146% (61/61 flow directions) |

![Top-1 accuracy against candidate pool size for the nearest-signature and nonlinear one-sparse estimators](report_figures/out/f07_candidate_pool.png)

The fourteen final figures, their inputs and their checks are described in
[`report_figures/README.md`](report_figures/README.md). The full evidence
record is in [`docs/PROJECT_GUIDE.md`](docs/PROJECT_GUIDE.md),
[`docs/RESEARCH_LOG.md`](docs/RESEARCH_LOG.md) and the pre-declared study
protocols in [`docs/`](docs/).

## Repository structure

| Path | Contents |
| --- | --- |
| [`forward-model-refined/`](forward-model-refined/) | Network, hydraulic solver, sensitivity and measurement code |
| [`inverse-model/`](inverse-model/) | Inverse solvers, metrics, refinement, experiments and notebooks |
| [`scripts/`](scripts/) | Entry points: network generation, benchmarks, representation and candidate-density studies, figure builders |
| [`report_figures/`](report_figures/) | The final figure package: fourteen figures rebuilt from retained data, with an input hash lock and export QA |
| [`extensions/localisation/`](extensions/localisation/) | Separately packaged localisation implementation with its own tests and L-Town adapter |
| [`tests/`](tests/) | Unit, integration, schema and scientific regression tests |
| [`data/`](data/) | Network datasets, the raw GIS snapshot and the L-Town benchmark files |
| [`results/`](results/) | Retained, hash-addressed evidence for every study; see [`results/README.md`](results/README.md) |
| [`docs/`](docs/) | Project guide, reproduction notes, research log, protocols and dated records |

The research code keeps its original layout (`forward-model-refined/` and
`inverse-model/` are imported by path) because frozen result manifests record
exact source paths and hashes.

## Reproducing

### Get the code

Result files are stored with [Git LFS](https://git-lfs.com/). A full clone is
about 1 GB of Git history plus about 2 GB of LFS files. For the code and small
files only:

```bash
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/spar473/leak-detection-in-water-networks.git
```

Fetch the LFS files later with `git lfs pull`, or a subset with
`git lfs pull --include "results/final/**"`.

### Set up the environment

CPython 3.12 is required. Either use conda:

```bash
conda env create -f environment.yml
conda activate leak-detection
```

or a virtual environment with the same pins CI uses:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-external-validation.lock.txt -r requirements-dev.txt
```

### Run the checks

```bash
python -m pytest
```

On the verified run (1 December 2026, macOS, CPython 3.12.15), 854 tests passed
and 31 were skipped, in about two minutes with LFS files present.

### Rebuild the figures

The figures are set in [Inter](https://rsms.me/inter/), which must be installed
system-wide; no font files are stored in this repository.

```bash
python -m pip install --target report_figures/_vendor -r report_figures/requirements-qa.txt
python report_figures/make_all.py
```

`make_all.py` verifies every input hash before writing, rebuilds all fourteen
figures into `report_figures/out/` and runs the export QA.

### Re-run studies

The main entry points are listed in [`docs/REPRODUCTION.md`](docs/REPRODUCTION.md),
with the safe command order and output-directory rules. For example:

```bash
python scripts/reproduce_current_baseline.py      # prints the dependency-ordered command map
python scripts/run_canonical_benchmark.py
python scripts/run_nonlinear_refinement_benchmark.py
```

Write new runs to a new directory rather than over the retained evidence.

### Tests that skip on a fresh clone

Thirty checks skip on a fresh clone, each with a reason naming the missing or
changed input. They run again, unchanged, once that input is present.

- **Generated results that were never committed (19).** Some workstream
  outputs match `results/**/*.csv` in `.gitignore`. Regenerate them with
  `scripts/benchmarks/run_point_vs_set_estimation.py` and
  `analyse_point_vs_set_estimation.py`, or `scripts/epanet_large_network_closure.py`.
- **Frozen records older than later edits (10).** The Phase 2 and Phase 3
  source records and the packed-network `MANIFEST.json` were written before
  files they hash were edited. The records are kept unchanged as evidence.
- **Figure environment (1).** The candidate-density figures were produced under
  CPython 3.12.10 and SciPy 1.18.1.

The packed-probe regression reads a historical file with `git show`, so it
skips in a shallow clone.

## Data availability

The repository includes the input data used by the studies:

- **Network geometry** in [`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`](data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/):
  a snapshot of Porirua City Council water assets (pipes, hydrants, valves,
  reservoirs and fittings) from the Wellington Water ArcGIS service, with its
  [provenance record](data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/PROVENANCE.md).
  To obtain current data, query the provider's service:
  `https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/PCC_3_Waters_Underground_Services/MapServer`
  (layers 6, 7, 8, 12 and 13).
- **L-Town benchmark** in [`data/ltown/`](data/ltown/): the L-Town network model
  and 2018–2019 SCADA and leakage files from the BattLeDIM competition
  (Vrachimis et al., 2022), available from its [Zenodo record](https://zenodo.org/record/6641304)
  under CC BY 4.0.

The GIS service states its copyright as Wellington Water Ltd and Porirua City
Council and does not state a reuse licence. The snapshot is included, with
attribution, so that the network construction can be reproduced; for any other
use, check the terms with Wellington Water. The MIT licence covers this
repository's code and documentation, not third-party data.

All pressures, demands, sensors and leaks in the studies are synthetic or
modelled assumptions on top of this geometry.

## Main limitations

- The hydraulic model omits pumps, valves, tanks, transients, controls,
  pressure-dependent demand and leaks, and multiple fixed-head sources.
- Public GIS geometry gives context but is not a calibrated operational model.
- Sensitivity matrices are local linear approximations and may not transfer to
  larger leaks or other operating states.
- Sensor scarcity and nearly parallel sensitivity columns create unavoidable
  ambiguity; exact-node accuracy should not be read as the only result.
- Field pressure data and confirmed leaks would be needed before any
  operational claim.

The EPANET follow-up is reported in
[EPANET matched-equation validation](docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md).

## Authors and contributions

This was a two-person Part IV project in the Department of Engineering Science
and Biomedical Engineering, University of Auckland.

- **Sooyoung Park** ([`spar473`](https://github.com/spar473))
- **Tharun Pillay** ([`tpil529`](https://github.com/tpil529))

The forward hydraulic solver, its EPANET verification, the sensitivity
construction and the estimator implementations were developed jointly.
Sooyoung Park designed, ran and analysed the 770-node network, its Exact and
Map representations, and the network-reduction, candidate-pool, truth-site,
leak-size, noise and sensor studies. Tharun Pillay investigated multiple leaks,
unknown leak counts, staged refinement, adaptive shortlisting with graph-based
inspection zones, and passive and active follow-up tests on the 45-node
development network, and packaged the implementation in
[`extensions/localisation/`](extensions/localisation/). Each author wrote a
separate Part IV report; the Git history records who committed each change.

## Acknowledgements

The project was supervised by Dr Oliver Maclaren and Dr Ruanui Nicholson
(University of Auckland), with thanks for their guidance and critical feedback
throughout the year.

Network geometry: Wellington Water and Porirua City Council, who make their GIS
asset data publicly available through the Wellington Water GIS service. Benchmark network: the L-Town model and data from the
Battle of the Leakage Detection and Isolation Methods (BattLeDIM), Vrachimis
et al. (2022), [Zenodo](https://zenodo.org/record/6641304), CC BY 4.0. Figures are set in
[Inter](https://rsms.me/inter/) by Rasmus Andersson.

## Licence

The code and documentation are released under the [MIT licence](LICENSE).
Third-party data keep their original terms; see [Data availability](#data-availability).

## How to cite

Use GitHub's **Cite this repository** button, or the metadata in
[`CITATION.cff`](CITATION.cff).
