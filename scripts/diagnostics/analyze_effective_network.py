"""Command-line entry point for regional/effective-network inverse analysis."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from research_pipeline.effective_network_deep_analysis import main


if __name__ == "__main__":
    main()
