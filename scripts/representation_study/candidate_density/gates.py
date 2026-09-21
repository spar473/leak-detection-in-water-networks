"""Candidate-density gates. Replacements for the E1-E5 gates, not removals."""
from __future__ import annotations

import importlib.metadata
import platform
from pathlib import Path

from network_design.localisation_validation import sha256_of

from representation_study.candidate_density.config import (
    ADDENDUM_01,
    ADDENDUM_02,
    CD_CONFIG,
    PREDECLARATION,
)
from representation_study.gates import require


def predeclaration_gate(path: Path = PREDECLARATION):
    """Hash the study's own pre-declaration and match the pinned value.

    Fails closed while the hash is unpinned or the document is absent, which is
    the intended state until the pre-declaration is committed.
    """
    require(CD_CONFIG.predeclaration_sha256 is not None, "predeclaration_unpinned",
            path=str(path),
            detail="CandidateDensityConfig.predeclaration_sha256 is None; commit the "
                   "pre-declaration and pin its SHA-256 before any run.")
    require(Path(path).exists(), "predeclaration_missing", path=str(path))
    actual = sha256_of(Path(path))
    require(actual == CD_CONFIG.predeclaration_sha256, "predeclaration",
            expected=CD_CONFIG.predeclaration_sha256, actual=actual)
    return actual


def addendum_gate(path: Path = ADDENDUM_01):
    """Require the exact additive protocol revision authorised for Stage 1."""
    require(
        CD_CONFIG.addendum_01_sha256 is not None,
        "addendum_01_unpinned",
        path=str(path),
    )
    require(Path(path).exists(), "addendum_01_missing", path=str(path))
    actual = sha256_of(Path(path))
    require(
        actual == CD_CONFIG.addendum_01_sha256,
        "addendum_01",
        expected=CD_CONFIG.addendum_01_sha256,
        actual=actual,
    )
    return actual


def addendum_02_gate(path: Path = ADDENDUM_02):
    """Require the exact second additive protocol revision."""
    require(
        CD_CONFIG.addendum_02_sha256 is not None,
        "addendum_02_unpinned",
        path=str(path),
    )
    require(Path(path).exists(), "addendum_02_missing", path=str(path))
    actual = sha256_of(Path(path))
    require(
        actual == CD_CONFIG.addendum_02_sha256,
        "addendum_02",
        expected=CD_CONFIG.addendum_02_sha256,
        actual=actual,
    )
    return actual


def environment_gate():
    """System Python with the declared numpy/scipy. Any mismatch is a hard fail."""
    actual = {}
    for package, expected in CD_CONFIG.python_packages:
        found = importlib.metadata.version(package)
        actual[package] = found
        require(found == expected, "environment_package",
                package=package, expected=expected, actual=found)
    # The repo .venv is what aborted E2_extended; refuse to run inside it.
    import sys
    executable = Path(sys.executable).resolve()
    require(".venv" not in executable.parts, "environment_venv", executable=str(executable))
    return {"python_version": platform.python_version(), "executable": str(executable), **actual}


def truth_gate(context):
    """Unchanged from E1-E5: 9 locations, 10 records, PN0466 -> [C6, C9]."""
    equivalence = context.equivalence
    require(equivalence.n_locations == CD_CONFIG.expected_truth_locations
            and equivalence.n_records == CD_CONFIG.expected_truth_records,
            "truth_identity", locations=equivalence.n_locations, records=equivalence.n_records)
    require(tuple(equivalence.location_parent_node_ids) == tuple(CD_CONFIG.truth_ids),
            "truth_ids", actual=tuple(equivalence.location_parent_node_ids))
    index = equivalence.location_parent_node_ids.index("PN0466")
    duplicate = [equivalence.candidate_ids[i] for i in equivalence.location_to_records[index]]
    require(duplicate == ["C6", "C9"], "truth_pn0466_equivalence", actual=duplicate)
    return {"locations": equivalence.n_locations, "records": equivalence.n_records}


def pool_gate(context, pool_ids, declared_size):
    """New: the search pool is well formed and contains every truth location."""
    pool = tuple(pool_ids)
    require(len(set(pool)) == len(pool), "pool_unique",
            size=len(pool), unique=len(set(pool)))
    require(len(pool) == int(declared_size), "pool_size",
            declared=int(declared_size), actual=len(pool))
    missing = [n for n in CD_CONFIG.truth_ids if n not in set(pool)]
    require(not missing, "pool_contains_truth", missing=missing)
    require(CD_CONFIG.source_id not in set(pool), "pool_excludes_source",
            source=CD_CONFIG.source_id)
    mapping = context.arm_indices[CD_CONFIG.arm]
    unresolved = [n for n in pool if n not in mapping]
    require(not unresolved, "pool_resolves_on_arm", arm=CD_CONFIG.arm,
            unresolved=unresolved[:10])
    parent = context.arm_indices.get("parent", {})
    if parent:
        unresolved_parent = [n for n in pool if n not in parent]
        require(not unresolved_parent, "pool_resolves_on_parent",
                unresolved=unresolved_parent[:10])
    return {"size": len(pool), "declared": int(declared_size)}


def trial_count_gate(selected_cases, conditions, methods):
    """The truth grid stays exactly 1728 trials however the pool changes.

    A trial is one (case, condition) pair. Both estimators score the same
    trial, so the stored row count is ``trials * len(methods)``; 1728 is the
    trial count, not the row count.
    """
    trials = len(selected_cases) * len(conditions)
    require(trials == CD_CONFIG.expected_trials, "truth_grid_size",
            expected=CD_CONFIG.expected_trials, actual=trials,
            cases=len(selected_cases), conditions=len(conditions))
    return {"trials": trials, "rows": trials * len(methods)}
