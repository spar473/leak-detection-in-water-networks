"""Sparse inverse problem solvers for water network leak localization."""

import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent
FORWARD_MODEL_ROOT = PROJECT_ROOT / "forward-model-refined"

for path in (PACKAGE_ROOT, FORWARD_MODEL_ROOT, PROJECT_ROOT):
    path_str = str(path)
    if path.exists() and path_str not in sys.path:
        sys.path.insert(0, path_str)

from .solvers import (
    InverseSolver,
    LassoSolver,
    NNLSSolver,
    OlsSolver,
    PositiveElasticNetSolver,
    PositiveRidgeSolver,
    RidgeSolver,
)
from .metrics import LeakLocalizationMetrics, print_metrics

__version__ = "0.1.0"
__all__ = [
    "LassoSolver",
    "OlsSolver",
    "NNLSSolver",
    "PositiveRidgeSolver",
    "PositiveElasticNetSolver",
    "RidgeSolver",
    "InverseSolver",
    "LeakLocalizationMetrics",
    "print_metrics",
]
