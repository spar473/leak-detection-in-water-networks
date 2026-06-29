"""Sparse inverse problem solvers for water network leak localization."""

import sys
from pathlib import Path
import os

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

PACKAGE_ROOT = Path(__file__).resolve().parent
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

try:
    from .solvers import InverseSolver, LassoSolver, OlsSolver, RidgeSolver
    from .metrics import LeakLocalizationMetrics, print_metrics
except ImportError:
    from solvers import InverseSolver, LassoSolver, OlsSolver, RidgeSolver
    from metrics import LeakLocalizationMetrics, print_metrics

try:
    from .data_loaders import DataManager, ScenarioLoader, SensitivityMatrixBuilder
except ImportError:
    DataManager = None
    ScenarioLoader = None
    SensitivityMatrixBuilder = None

__version__ = "0.1.0"
__all__ = [
    "LassoSolver",
    "OlsSolver",
    "RidgeSolver",
    "InverseSolver",
    "DataManager",
    "ScenarioLoader",
    "SensitivityMatrixBuilder",
    "LeakLocalizationMetrics",
    "print_metrics",
]
