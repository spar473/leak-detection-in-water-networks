from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit_phase0_py312_reproduction.py"
SPEC = importlib.util.spec_from_file_location("audit_phase0_py312_reproduction", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_portable_source_normalises_project_prefix() -> None:
    assert module.portable_source("/tmp/project/data/current/case/test.csv") == "data/current/case/test.csv"
    assert module.portable_source("results/current/case/result.csv") == "results/current/case/result.csv"


def test_dataframe_difference_separates_numeric_and_path_differences() -> None:
    original = pd.DataFrame({"value": [1.0, 2.0], "source_file": ["data/current/a.csv", "data/current/b.csv"]})
    reproduced = pd.DataFrame(
        {"value": [1.0, 2.5], "source_file": ["/tmp/repo/data/current/a.csv", "/tmp/repo/data/current/b.csv"]}
    )
    result = module.dataframe_difference(original, reproduced)
    assert result["schema_equal"] is True
    assert result["nonnumeric_difference_count"] == 0
    assert result["numeric_difference_count"] == 1
    assert result["maximum_numeric_absolute_difference"] == 0.5
