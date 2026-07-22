"""Shared repository paths and import helpers for maintained scripts/tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"
DATA_DIR = ROOT / "data"
GENERATED_NETWORK_DIR = DATA_DIR / "networks_generated"
MIXED_NETWORK_DIR = DATA_DIR / "networks_generated_mixed"
SYNTHETIC_DATA_DIR = DATA_DIR / "synthetic"
PLOTS_DIR = ROOT / "plots"
RESULTS_DIR = ROOT / "results"


def add_project_paths(include_root: bool = False) -> None:
    """Ensure repo-local modules can be imported from scripts anywhere."""
    paths = [FORWARD_MODEL_DIR, INVERSE_MODEL_DIR]
    if include_root:
        paths.insert(0, ROOT)

    for path in paths:
        path_str = str(path)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)


def default_network_dir(prefer_mixed: bool = False) -> Path:
    """Pick the most useful bundled network directory for local runs."""
    if prefer_mixed and MIXED_NETWORK_DIR.exists():
        return MIXED_NETWORK_DIR
    if GENERATED_NETWORK_DIR.exists():
        return GENERATED_NETWORK_DIR
    if MIXED_NETWORK_DIR.exists():
        return MIXED_NETWORK_DIR
    return DATA_DIR
