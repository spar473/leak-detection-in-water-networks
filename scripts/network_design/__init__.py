"""Canonical parent-network construction for the Option B network-reduction study.

This package builds the provenance-preserving *parent* representation that every
reduction method (``map_reduced``, ``exact_reduced``, ``heuristic_reduced``) must
descend from. It deliberately contains **no** hydraulic reduction logic: see
``docs/network_redesign_option_b_design_note.md`` for the workstream scope.
"""

from __future__ import annotations

__all__ = ["source_snapshot", "parent_graph"]
