"""Shared pytest import-path setup for the repository's legacy source layout."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTEST_CACHE = ROOT / ".pytest_cache"

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("MPLCONFIGDIR", str(PYTEST_CACHE / "matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(PYTEST_CACHE / "xdg"))

IMPORT_PATHS = (
    ROOT,
    ROOT / "scripts",
    ROOT / "inverse-model",
    ROOT / "forward-model-refined",
    ROOT / "data" / "real_life_like",
)

for path in reversed(IMPORT_PATHS):
    path_text = str(path)
    if path_text not in sys.path:
        sys.path.insert(0, path_text)
