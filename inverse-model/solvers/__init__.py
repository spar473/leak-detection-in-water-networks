"""
Inverse solvers for leak localization.

Phase 2: Sparse inverse problem solvers
- LASSO (L1 regularization)
- Ridge (L2 regularization)
- NNLS / positive Ridge (true non-negative constraints)
- Bayesian (future)
"""

from .base import InverseSolver
from .elastic_net import PositiveElasticNetSolver
from .lasso import LassoSolver
from .nnls import NNLSSolver
from .ols import OlsSolver
from .positive_ridge import PositiveRidgeSolver
from .ridge import RidgeSolver

__all__ = [
    "InverseSolver",
    "LassoSolver",
    "RidgeSolver",
    "OlsSolver",
    "NNLSSolver",
    "PositiveRidgeSolver",
    "PositiveElasticNetSolver",
]
