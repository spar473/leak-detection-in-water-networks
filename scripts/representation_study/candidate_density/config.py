"""Candidate-density study config: truth and pool decoupled.

Separate from ``representation_study.config`` on purpose. The E1-E5 config and
its pinned pre-declaration hash are not touched by this study.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from representation_study.config import CONFIG as E2_CONFIG
from representation_study.config import ROOT

PREDECLARATION = ROOT / "docs/CANDIDATE_DENSITY_PREDECLARATION.md"
ADDENDUM_01 = ROOT / "docs/CANDIDATE_DENSITY_ADDENDUM_01.md"
ADDENDUM_02 = ROOT / "docs/CANDIDATE_DENSITY_ADDENDUM_02.md"

#: Declared pool sizes, pre-declaration section 3.
POOL_SIZES = (9, 20, 45, 90, 178)
#: Nodes each chain contributes on top of the truth 9, in nesting order.
CHAIN_INCREMENTS = {20: 11, 45: 36, 90: 81}


@dataclass(frozen=True)
class CandidateDensityConfig:
    #: SHA-256 of the exact pre-declaration bytes supplied for this study.
    #: The user explicitly waived the separate commit gate on 2026-09-22; run
    #: manifests must retain that waiver and the dirty-tree provenance.
    predeclaration_sha256: str | None = "221fb390f62d7fa4b8c71e69c1ac0833cc6df8f42688f20c0b995771518e0e6c"
    addendum_01_sha256: str | None = "834285934fb353bed9874e2fa85e3c2b65387827df44fb70b18672d88032c03e"
    addendum_02_sha256: str | None = "825667f4f8a3c59b3864c4f2d44571b24b83e054eba67b2a4180717c7b88c578"

    #: The 9 unique truth locations. Identical to the E1-E5 candidate set; they
    #: drive cases() and the noise bank, so the 1728-trial grid is unchanged.
    truth_ids: tuple[str, ...] = E2_CONFIG.candidate_ids
    expected_truth_locations: int = 9
    expected_truth_records: int = 10
    expected_trials: int = 1728

    source_id: str = "PN0000"
    arm: str = "exact_reduced"
    expected_network_nodes: int = 179

    chain_seed: int = 20260921
    n_chains: int = 50

    #: Environment contract, asserted at runner start.
    python_packages: tuple[tuple[str, str], ...] = (("numpy", "2.5.1"), ("scipy", "1.18.1"))

    results_root: Path = field(default=ROOT / "results/candidate_density/candidate_density_20260921")

    # Everything numeric is inherited unchanged from the E1-E5 config.
    @property
    def base(self):
        return E2_CONFIG


CD_CONFIG = CandidateDensityConfig()


def canonical_pool(context):
    """The declared P = 178 pool: every non-source node, in a fixed order.

    The retained nine truth locations come first in E2 order, followed by the
    169 other non-source nodes sorted by node ID. Every smaller pool is an
    *ordered subsequence* of this order. That property is load bearing: the
    nonlinear tie draw indexes into the tie set by position, while the linear
    priority permutation indexes pool position.
    """
    available = set(context.arm_indices[CD_CONFIG.arm])
    truth = tuple(CD_CONFIG.truth_ids)
    missing = [node_id for node_id in truth if node_id not in available]
    if missing:
        raise ValueError(f"truth nodes missing from {CD_CONFIG.arm}: {missing}")
    remaining = sorted(available - set(truth) - {CD_CONFIG.source_id})
    pool = truth + tuple(remaining)
    if len(remaining) != 169 or len(pool) != CD_CONFIG.expected_network_nodes - 1:
        raise ValueError(
            f"candidate pool has {len(remaining)} non-truth and {len(pool)} total nodes; "
            "expected 169 and 178"
        )
    return pool
