"""Workspace-level import shim for the shared network generator."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow importing the package-style modules under leak-detection/src.
sys.path.insert(0, str(Path(__file__).parent / "leak-detection"))

from src.network_generator import NetworkParams, generate_random_network, export_to_csv_format

__all__ = [
    "NetworkParams",
    "generate_random_network",
    "export_to_csv_format",
]
