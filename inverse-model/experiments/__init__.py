"""Experiment entrypoints for inverse model benchmarks."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FORWARD_MODEL_ROOT = PROJECT_ROOT / "forward-model-refined"
INVERSE_MODEL_ROOT = PROJECT_ROOT / "inverse-model"

for path in (FORWARD_MODEL_ROOT, INVERSE_MODEL_ROOT, PROJECT_ROOT):
    path_str = str(path)
    if path.exists() and path_str not in sys.path:
        sys.path.insert(0, path_str)

from .full_experiment import ExperimentConfig, run_full_experiment

__all__ = ["ExperimentConfig", "run_full_experiment"]
