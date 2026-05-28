"""
Inverse solvers for leak localization.

Phase 2: Sparse inverse problem solvers
- LASSO (L1 regularization)
- Ridge (L2 regularization)
- Bayesian (future)
"""

from .base import InverseSolver
from .lasso import LassoSolver
from .ols import OlsSolver
from .ridge import RidgeSolver

__all__ = ["InverseSolver", "LassoSolver", "RidgeSolver", "OlsSolver"]
