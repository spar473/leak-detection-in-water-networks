"""Predeclared network-representation experiments."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _directory in ("forward-model-refined", "inverse-model"):
    _path = str(ROOT / _directory)
    if _path not in sys.path:
        sys.path.insert(0, _path)
