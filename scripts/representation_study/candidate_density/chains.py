"""Nested random candidate chains, pre-declaration section 3."""
from __future__ import annotations

import numpy as np

from representation_study.candidate_density.config import (
    CD_CONFIG,
    CHAIN_INCREMENTS,
    POOL_SIZES,
    canonical_pool,
)
from representation_study.gates import require


def build_chains(context, *, seed=None, n_chains=None):
    """Return ``{chain_index: {P: ordered pool}}`` plus the raw permutations.

    Each chain is a uniform random permutation of the 169 non-truth nodes; the
    first 11 / 36 / 81 of them join the truth 9 to make P = 20 / 45 / 90. That
    construction makes 9 subset 20 subset 45 subset 90 subset 178 hold inside
    every chain by design, which the gate below then verifies rather than
    assumes.
    """
    seed = CD_CONFIG.chain_seed if seed is None else seed
    n_chains = CD_CONFIG.n_chains if n_chains is None else n_chains

    full = canonical_pool(context)
    truth = tuple(CD_CONFIG.truth_ids)
    non_truth = [n for n in full if n not in set(truth)]
    require(len(non_truth) == 169, "chain_non_truth_count", actual=len(non_truth))

    rng = np.random.default_rng(seed)
    chains, permutations = {}, {}
    for index in range(n_chains):
        order = [non_truth[i] for i in rng.permutation(len(non_truth))]
        permutations[index] = order
        pools = {9: truth}
        for size, take in CHAIN_INCREMENTS.items():
            members = set(truth) | set(order[:take])
            # Emit in canonical order so every pool is an ordered subsequence
            # of the 178 pool; the nonlinear tie draw depends on that.
            pools[size] = tuple(n for n in full if n in members)
        pools[178] = full
        chains[index] = pools
    return chains, permutations


def chain_gate(chains, canonical_order=None):
    """Nesting holds, the truth 9 are everywhere, the source is nowhere."""
    truth = set(CD_CONFIG.truth_ids)
    canonical_order = tuple(canonical_order) if canonical_order is not None else None
    canonical_positions = None if canonical_order is None else {
        node_id: position for position, node_id in enumerate(canonical_order)
    }
    for index, pools in chains.items():
        require(tuple(sorted(pools)) == tuple(sorted(POOL_SIZES)), "chain_pool_sizes",
                chain=index, actual=sorted(pools))
        for size in POOL_SIZES:
            pool = pools[size]
            require(len(pool) == size, "chain_pool_size", chain=index, P=size, actual=len(pool))
            require(len(set(pool)) == size, "chain_pool_unique", chain=index, P=size)
            require(truth.issubset(set(pool)), "chain_pool_truth", chain=index, P=size,
                    missing=sorted(truth - set(pool)))
            require(CD_CONFIG.source_id not in set(pool), "chain_pool_source",
                    chain=index, P=size)
            if canonical_positions is not None:
                positions = [canonical_positions[node_id] for node_id in pool]
                require(positions == sorted(positions), "chain_pool_ordered_subsequence",
                        chain=index, P=size, positions=positions)
        ordered = sorted(POOL_SIZES)
        for smaller, larger in zip(ordered, ordered[1:]):
            require(set(pools[smaller]).issubset(set(pools[larger])), "chain_nesting",
                    chain=index, smaller=smaller, larger=larger)
    return {"chains": len(chains), "pool_sizes": list(POOL_SIZES),
            "ordered_subsequence_checked": canonical_order is not None}
