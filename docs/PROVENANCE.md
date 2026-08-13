# Provenance

This branch was curated as an orphan from the implementation at immutable
source commit `4ec64efd448cf2cda3203860982beb83da7de139` on the P4P `Regression`
line. The earlier conceptual checkpoint is `f5b5a59`, but its older code and
generated artifacts were not used as the implementation source.

## Source ledger

| Baseline module | Original path | Original Git blob |
| --- | --- | --- |
| `p4p.forward` exports | `forward-model-refined/core/__init__.py` | `079a6a191635dc9fc6a2f8531556b3c1633992c7` |
| Hydraulic equations | `forward-model-refined/core/hydraulics.py` | `775047a4c4c74208b672e9d6dcd51938997e8a19` |
| Network model | `forward-model-refined/core/network.py` | `e19e13a8a0b827c335bb7d375a2d02263d6e80d0` |
| Hydraulic solver | `forward-model-refined/core/solver.py` | `1c1c4f2620612211e671158da55a86944f5db31a` |
| Sensitivity analysis | `forward-model-refined/core/sensitivity.py` | `5af77cd51c58d87a3e0c9997cf10e75f31a78a02` |
| Measurement helper | `forward-model-refined/simulation/measurement.py` | `04d8df81f759cbb031369758d3b17567354f7b40` |
| Inverse interface | `inverse-model/solvers/base.py` | `ce68dbca25f97ba9d69709f31aa5fe071fbf8f16` |
| LASSO | `inverse-model/solvers/lasso.py` | `a6c4b64aee5e717ed98bf8c83b738bed938d0a8c` |
| Ridge | `inverse-model/solvers/ridge.py` | `bfdbcf0e978f22b20468ccc978cb0f00453e30cc` |

## Curating transformations

- Relocated the implementation into the conventional `src/p4p/` package.
- Adapted imports and package exports without changing the retained numerical
  algorithms.
- Removed the JSON compatibility method because its loader and dataset surface
  are deliberately excluded.
- Trimmed inverse exports to `InverseSolver`, `LassoSolver`, and `RidgeSolver`.
- Added baseline-specific packaging, documentation, CI, direct inverse tests,
  and a deterministic in-memory example.
- Migrated no dataset, result, report, frozen protocol, or scientific claim.

The original branches remain the evidence authorities. This branch is a code
baseline and must not be cited as independent reproduction of their findings.
