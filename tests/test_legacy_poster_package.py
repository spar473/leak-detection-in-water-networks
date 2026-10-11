"""Mathematical and numerical boundaries for the new approved figure package."""

import itertools

import numpy as np
import pytest
from scipy.stats import hypergeom

from scripts.visual_reports.legacy_poster_package.common import assert_permutations
from scripts.visual_reports.legacy_poster_package.epanet import resistance
from scripts.visual_reports.legacy_poster_package.evidence import bvls_kkt


@pytest.mark.parametrize("P", [1, 2, 3, 4, 5])
def test_pool_growth_is_search_restriction_not_shortlist_growth(P):
    # Tiny enumerated universe: two competitors beat truth, two do not.
    pools = list(itertools.combinations(range(4), P - 1))
    for k in (1, 3, 5, 10):
        explicit = np.mean([1 + sum(c < 2 for c in pool) <= k for pool in pools])
        assert hypergeom.cdf(min(k, P) - 1, 4, 2, P - 1) == pytest.approx(explicit)


def test_178_rankings_reject_int8_overflow_and_duplicates():
    assert_permutations(np.arange(178, dtype=np.uint16)[None, :], 178)
    with pytest.raises(ValueError):
        assert_permutations(np.arange(178).astype(np.int8)[None, :], 178)
    invalid = np.arange(178, dtype=np.uint16)[None, :]
    invalid[0, -1] = 0
    with pytest.raises(ValueError):
        assert_permutations(invalid, 178)


def test_bvls_boundary_roundoff_is_distinct_from_real_stationarity_failure():
    A = np.eye(2)
    y = np.array([[1.0, -1.0]])
    good = np.array([[1.0, 1e-23]])
    violation, tolerance = bvls_kkt(A, y, good)
    assert violation[0] < 1e-12 and tolerance[0] > 1e-23
    bad = np.array([[0.7, 0.1]])
    assert bvls_kkt(A, y, bad)[0][0] > 0.1


def test_equivalent_diameter_preserves_actual_engine_resistance():
    from scripts.visual_reports.legacy_poster_package.epanet import SI_HW

    r = np.array([1e2, 1e6, 1e10])
    L = np.array([5.0, 100.0, 1200.0])
    C = np.array([100.0, 110.0, 130.0])
    D = (SI_HW * L / (C**1.852 * r)) ** (1 / 4.871)
    np.testing.assert_allclose(resistance(L, D, C), r, rtol=1e-14)
