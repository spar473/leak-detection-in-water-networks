"""Command-line entry point for topology-vs-localisation-error analysis."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from research_pipeline.topology_localisation_analysis import main


if __name__ == "__main__":
    main()
