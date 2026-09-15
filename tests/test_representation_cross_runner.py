"""Protect physical-index and saved-observation use in the new Parent comparisons."""
from types import SimpleNamespace

import numpy as np
from representation_study.arms import Case
from representation_study.experiments import cross_representation as cross


def test_map_verification_uses_map_indices_and_saved_parent_truth(monkeypatch):
    case = Case(195, 0, "PN0399", 0, 0.05, 0)
    map_arm = object()
    context = SimpleNamespace(
        arms={"map_reduced": map_arm},
        demands={"map_reduced": {"controlled": [np.array([0., 1., 2.])]},
                 "parent": {"controlled": [np.array([0., 1., 2.])]}},
        sensitivities={"map_reduced": np.zeros((2, 12, 10))},
        equivalence=SimpleNamespace(location_to_records=[[i] for i in range(9)]),
        hop=np.zeros((9, 9)), length=np.zeros((9, 9)),
    )
    sensors, candidates = list(range(1, 13)), list(range(20, 29))
    clean = np.arange(12, dtype=float) / 10
    monkeypatch.setattr(cross, "_CONTEXT", context)
    monkeypatch.setattr(cross, "_NOISE", SimpleNamespace(vector=lambda *args: np.ones(12)))
    monkeypatch.setattr(cross, "_TRUTH", {"case_ids": np.array([case.case_id]), "parent_operational": clean[None, :]})
    monkeypatch.setattr(cross, "arm_layout", lambda *args: (sensors, candidates))
    builds = []

    def probe(arm, demands, sensor_nodes, profile, role):
        result = SimpleNamespace(solver=SimpleNamespace(n_solver_calls_total=0), role=role)
        builds.append((arm, sensor_nodes, profile, role, result))
        return result

    monkeypatch.setattr(cross, "exact_probe", probe)
    monkeypatch.setattr(cross, "estimate_trial", lambda **kwargs: kwargs)
    rows, _ = cross.inverse_case((case, "map_reduced", [(0.1, 0)], frozenset()))
    assert len(rows) == 2
    assert all(item[0] is map_arm and item[1] == sensors for item in builds)
    assert all(r["verify_probe"].role == "truth" and r["probe"].role == "search" for r in rows)
    assert all(r["candidates"] == candidates and np.array_equal(r["clean"], clean) for r in rows)
    assert all(r["experiment"] == "E4" and r["truth_arm"] == "parent" for r in rows)


def test_grid_conditions_keep_clean_once_and_all_declared_replicates():
    grid = cross.conditions(3)
    assert len(grid) == 16
    assert grid.count((0., -1)) == 1
    assert {replicate for sigma, replicate in grid if sigma > 0} == {0, 1, 2}
