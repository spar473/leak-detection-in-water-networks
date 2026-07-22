# Focused type-check audit

The retained v1 report recorded 88 findings on its historical focused scope.
The first expanded v1+v2 pass over eight files reported 144 errors; after
straightforward callback typing, dataframe narrowing, and return-type fixes,
the same expanded command reports 122 errors: 91 in retained v1 files and 31
in v2 files. The historical 88 and expanded 122 counts are not directly
comparable because the latter covers the v2 implementation and tests as well.

Remaining expanded findings are classified by their Pyright boundary:

| category | count | treatment |
|---|---:|---|
| `genuine_type_defect` | 0 | no known runtime type defect remains from the focused review |
| `missing_type_narrowing` | 6 | retained optional-member paths at dynamic library boundaries |
| `third_party_stub_limitation` | 8 | matplotlib private-export/stub limitations in retained v1 plotting code |
| `dynamic_dataframe_boundary` | 108 | pandas dynamic column, groupby and overload inference |

The pass reduced 22 expanded findings without a file-wide disable. Remaining
pandas/matplotlib findings require a broader typed-schema refactor and are not
suppressed. Ruff, compilation, runtime tests, and generated-artifact validation
remain the executable correctness gates.
