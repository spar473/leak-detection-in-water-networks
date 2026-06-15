#!/usr/bin/env python3
"""Evaluate generated scenario CSVs and render diagnostic plots.

This is the entry point for the older generated-scenario workflow. It loads
existing train/test CSVs, runs Ridge/LASSO evaluation and refinement, then
writes per-scenario figures and summary tables.

For the current research pipeline that simulates leaks and compares OLS,
Ridge, LASSO, effective networks, regional search, and maintenance scoring,
use:

    python scripts/run_full_experiment.py --network <network.json>
"""

from __future__ import annotations

from research_pipeline.legacy_scenario_evaluator import main


if __name__ == "__main__":
    main()

