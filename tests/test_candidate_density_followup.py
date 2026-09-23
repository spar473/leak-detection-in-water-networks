"""Candidate-density follow-up: strata, boundary sets, noise pairing, scoring.

These pin the pure parts of ``followup.py`` that the pre-declaration fixes:
the boundary-set rule, the slot pairing that reuses Stage 2 noise and tie keys,
the declared grid sizes, and the C1 decision rule. Inference is not run here.
"""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd
import pytest
from representation_study.candidate_density import followup as f
from representation_study.candidate_density.replay_check import trial_keys_for
from representation_study.config import CONFIG
from representation_study.estimators import linear_priority_key


def test_boundary_set_rules():
    graph = nx.Graph()
    # A - x1 - x2 - B series chain, with a dead-end tree d1 - d2 hanging off x1,
    # and a dead end e hanging directly off A.
    graph.add_edges_from([("A", "x1"), ("x1", "x2"), ("x2", "B"), ("x1", "d1"), ("d1", "d2"), ("A", "e"),
                          ("A", "B")])
    retained = {"A", "B"}
    assert f.boundary_set(graph, "A", retained) == ("A",)
    assert f.boundary_set(graph, "e", retained) == ("A",)
    assert f.boundary_set(graph, "x2", retained) == ("A", "B")
    # A dead end attached to a series interior is not exactly representable.
    assert f.boundary_set(graph, "d2", retained) == ("A", "B")


def test_declared_grid_sizes():
    assert len(f.CONDITIONS) == 6
    assert f.CONDITIONS[0] == (0.0, -1)
    assert all(replicate == 0 for sigma, replicate in f.CONDITIONS[1:])
    assert f.PER_STRATUM * len(f.STRATA) * len(CONFIG.states) * len(f.MAGNITUDES) * len(f.CONDITIONS) == 1944
    assert abs(sum(f.PARENT_NODE_SHARES.values()) - 1.0) < 1e-12


class _Context:
    class states:
        state_ids = [str(s) for s in (0, 195, 34, 114)]


@pytest.mark.parametrize("slot", [0, 4, 8])
@pytest.mark.parametrize("fraction", [0.05, 0.10, 0.20])
def test_slot_case_reuses_original_noise_and_tie_keys(slot, fraction):
    """A new truth in slot s draws exactly original truth s's noise and tie keys."""
    new = f.slot_case(_Context, 114, "PN0999", slot, fraction)
    original = f.slot_case(_Context, 114, CONFIG.candidate_ids[slot], slot, fraction)
    assert new.source_scenario == slot * 3 + CONFIG.retained_magnitudes.index(fraction)
    for sigma, replicate in f.CONDITIONS:
        assert trial_keys_for(new, sigma, replicate) == trial_keys_for(original, sigma, replicate)
        assert np.array_equal(linear_priority_key(new, sigma, replicate),
                              linear_priority_key(original, sigma, replicate))
    assert new.case_id != original.case_id


def test_c1_decision_rule(monkeypatch):
    def frame(values, stratum):
        rows = []
        for index, value in enumerate(values):
            for estimator in f.METHODS:
                rows += [{"estimator": estimator, "stratum": stratum, "true_parent_node_id": f"{stratum}{index}",
                          "representative_hit": bool(i < round(value * 54))} for i in range(54)]
        return pd.DataFrame(rows)

    original = frame([0.9] * 9, "O")
    lower = frame([0.1] * 12, "R")
    same = frame([0.9] * 12, "R")
    assert f.c1_claim(original, lower)["per_estimator"][f.METHODS[0]]["verdict"] == "supported"
    assert f.c1_claim(original, same)["per_estimator"][f.METHODS[0]]["verdict"] == "equivalent"


def test_truth_block_interval_ignores_float_order_inside_a_tie_block():
    """Addendum 2: a 1-ULP reorder inside a tie block keeps the truth's interval."""
    def payload(residuals):
        ids = [f"N{i}" for i in range(len(residuals))]
        return {"true_parent_node_id": "N3",
                "candidate_records": [{"node_id": n, "relative_residual": r} for n, r in zip(ids, residuals)]}

    base = [0.5, 1.0, 1.0, 1.0, 1.0]
    shifted = [0.5, 1.0, np.nextafter(1.0, 0.0), 1.0, np.nextafter(1.0, 0.0)]
    assert f.truth_block_interval(payload(base)) == (2, 5)
    assert f.truth_block_interval(payload(shifted)) == (2, 5)
    # A singleton block is exactly the rank.
    assert f.truth_block_interval(payload([0.5, 0.7, 0.8, 0.6, 0.9])) == (2, 2)  # N3 = 0.6 is second smallest
