"""
Core physics engine for water networks.

This module provides:
  - WaterNetwork: data model for hydraulic networks
  - HydraulicSolver: Newton-Raphson solver for head/flow computation
  - SensitivityAnalyzer: Jacobian matrix (∂h/∂l) computation
  - Hydraulics: physical equations (head-loss, etc.)
"""

from .network import WaterNetwork
from .solver import HydraulicSolver
from .sensitivity import SensitivityAnalyzer
from .hydraulics import HeadLossModel

__all__ = [
    "WaterNetwork",
    "HydraulicSolver",
    "SensitivityAnalyzer",
    "HeadLossModel",
]
