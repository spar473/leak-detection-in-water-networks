"""Metrics for sensitivity-matrix preservation across network representations.

This module compares the leak-localisation sensitivity matrix ``A`` between the
canonical parent, the analytically exact reduction and the controlled
map-reduced arm. It computes metrics only - it never builds ``A`` itself and
never runs an inverse estimator.

The scientific definition of ``A`` is NOT redefined here. It is the project's
existing finite-difference definition from
:class:`core.sensitivity.SensitivityAnalyzer`:

    A[i, j] = ( h_i(leak eps at candidate node j) - h_i(no leak) ) / eps

with the project's forward-difference default and ``eps = 1e-5`` m3/s, the
value recorded in the checked-in reference scenario metadata
``data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json``.

Two conventions are inherited verbatim from existing project code rather than
re-derived:

* ``cosine_matrix`` follows ``scripts/build_phase1_ambiguity_supplement.py``:
  columns are L2-normalised, ``C = N.T @ N``, diagonal forced to exactly 1.0.
  That script *raises* on a zero-norm column; here a zero-norm column is
  reported instead of raising, because reporting a degenerate candidate is part
  of this phase's job.
* ``cosine_similarity`` follows ``scripts/validate_external_leak_sensitivity.py``,
  including its explicit zero-denominator branch.
* ``effective_rank`` and ``condition_number`` follow
  ``scripts/diagnostics/analyze_sensitivity_epsilon_stability.py``. Equality
  with those implementations is asserted by test.
"""

from __future__ import annotations

import numpy as np

#: Denominator below which a cosine is treated as undefined rather than divided.
ZERO_NORM_TOLERANCE = 1e-30


# ---------------------------------------------------------------------------
# column geometry
# ---------------------------------------------------------------------------


def column_norms(matrix: np.ndarray) -> np.ndarray:
    return np.linalg.norm(np.asarray(matrix, dtype=float), axis=0)


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    """Cosine between two vectors, matching validate_external_leak_sensitivity."""
    left = np.asarray(left, dtype=float)
    right = np.asarray(right, dtype=float)
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= ZERO_NORM_TOLERANCE:
        return 1.0 if np.allclose(left, right, rtol=0.0, atol=1e-15) else 0.0
    return float(np.dot(left, right) / denominator)


def cosine_matrix(matrix: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Candidate-by-candidate cosine matrix ``C_ij = cos(a_i, a_j)``.

    Returns ``(C, zero_norm_columns)``. Zero-norm columns are left as zero
    similarity to everything except themselves, and reported, rather than
    raising as the phase-1 supplement does.
    """
    matrix = np.asarray(matrix, dtype=float)
    norms = np.linalg.norm(matrix, axis=0)
    zero_norm = [int(i) for i in np.flatnonzero(norms <= ZERO_NORM_TOLERANCE)]
    safe = np.where(norms <= ZERO_NORM_TOLERANCE, 1.0, norms)
    normalised = matrix / safe
    if zero_norm:
        normalised[:, zero_norm] = 0.0
    cosines = normalised.T @ normalised
    np.fill_diagonal(cosines, 1.0)
    return cosines, zero_norm


def off_diagonal(matrix: np.ndarray) -> np.ndarray:
    """Upper-triangle off-diagonal entries, in deterministic order."""
    matrix = np.asarray(matrix, dtype=float)
    rows, cols = np.triu_indices(matrix.shape[0], k=1)
    return matrix[rows, cols]


# ---------------------------------------------------------------------------
# column preservation
# ---------------------------------------------------------------------------


def compare_columns(reference: np.ndarray, test: np.ndarray, labels: list[str]) -> list[dict]:
    """Per-candidate preservation metrics between two sensitivity matrices."""
    reference = np.asarray(reference, dtype=float)
    test = np.asarray(test, dtype=float)
    if reference.shape != test.shape:
        raise ValueError(f"matrix shapes differ: {reference.shape} vs {test.shape}")
    if len(labels) != reference.shape[1]:
        raise ValueError("labels must match the candidate-column count")

    rows = []
    for index, label in enumerate(labels):
        a_ref = reference[:, index]
        a_test = test[:, index]
        difference = a_test - a_ref
        ref_norm = float(np.linalg.norm(a_ref))
        test_norm = float(np.linalg.norm(a_test))
        rows.append(
            {
                "candidate_id": label,
                "abs_l2_error": float(np.linalg.norm(difference)),
                "relative_l2_error": (
                    float(np.linalg.norm(difference) / ref_norm)
                    if ref_norm > ZERO_NORM_TOLERANCE
                    else None
                ),
                "cosine_similarity": cosine_similarity(a_ref, a_test),
                "norm_ratio": (
                    float(test_norm / ref_norm) if ref_norm > ZERO_NORM_TOLERANCE else None
                ),
                "max_sensor_component_difference": float(np.max(np.abs(difference))),
                "reference_column_norm": ref_norm,
                "test_column_norm": test_norm,
            }
        )
    return rows


def summarise_columns(rows: list[dict]) -> dict:
    """Min / median / worst summary over per-candidate metrics."""

    def values(key: str) -> np.ndarray:
        return np.array([r[key] for r in rows if r[key] is not None], dtype=float)

    cosines = values("cosine_similarity")
    ratios = values("norm_ratio")
    relative = values("relative_l2_error")
    absolute = values("abs_l2_error")
    component = values("max_sensor_component_difference")

    def worst_label(key: str, pick) -> str | None:
        usable = [r for r in rows if r[key] is not None]
        if not usable:
            return None
        return pick(usable, key=lambda r: r[key])["candidate_id"]

    return {
        "candidates": len(rows),
        "cosine_similarity": {
            "min": float(cosines.min()) if cosines.size else None,
            "median": float(np.median(cosines)) if cosines.size else None,
            "max": float(cosines.max()) if cosines.size else None,
            "worst_candidate": worst_label("cosine_similarity", min),
        },
        "norm_ratio": {
            "min": float(ratios.min()) if ratios.size else None,
            "median": float(np.median(ratios)) if ratios.size else None,
            "max": float(ratios.max()) if ratios.size else None,
            "furthest_from_one_candidate": (
                min(
                    [r for r in rows if r["norm_ratio"] is not None],
                    key=lambda r: -abs(r["norm_ratio"] - 1.0),
                )["candidate_id"]
                if ratios.size
                else None
            ),
        },
        "relative_l2_error": {
            "median": float(np.median(relative)) if relative.size else None,
            "max": float(relative.max()) if relative.size else None,
            "worst_candidate": worst_label("relative_l2_error", max),
        },
        "abs_l2_error": {
            "median": float(np.median(absolute)) if absolute.size else None,
            "max": float(absolute.max()) if absolute.size else None,
        },
        "max_sensor_component_difference": {
            "median": float(np.median(component)) if component.size else None,
            "max": float(component.max()) if component.size else None,
        },
    }


def matrix_relative_error(reference: np.ndarray, test: np.ndarray) -> float:
    """Frobenius relative error over the whole matrix."""
    reference = np.asarray(reference, dtype=float)
    test = np.asarray(test, dtype=float)
    denominator = float(np.linalg.norm(reference))
    if denominator <= ZERO_NORM_TOLERANCE:
        return 0.0 if np.allclose(reference, test) else float("inf")
    return float(np.linalg.norm(test - reference) / denominator)


# ---------------------------------------------------------------------------
# ambiguity preservation
# ---------------------------------------------------------------------------


#: Descriptive similarity bands. These are LABELS for reporting how many
#: candidate pairs move between regimes; the project does not define
#: pass/fail ambiguity thresholds and none are invented here.
SIMILARITY_BANDS = (
    ("very_high", 0.99, 1.01),
    ("high", 0.95, 0.99),
    ("moderate", 0.80, 0.95),
    ("low", -1.01, 0.80),
)


def band_of(value: float) -> str:
    for name, lower, upper in SIMILARITY_BANDS:
        if lower <= value < upper:
            return name
    return "low"


def compare_ambiguity(
    reference: np.ndarray, test: np.ndarray, labels: list[str]
) -> dict:
    """Compare two candidate cosine matrices off-diagonal."""
    reference = np.asarray(reference, dtype=float)
    test = np.asarray(test, dtype=float)
    if reference.shape != test.shape:
        raise ValueError("ambiguity matrices must have the same shape")

    delta = test - reference
    rows, cols = np.triu_indices(reference.shape[0], k=1)
    off = delta[rows, cols]

    pairs = []
    band_changes = []
    for r, c in zip(rows, cols):
        reference_band = band_of(float(reference[r, c]))
        test_band = band_of(float(test[r, c]))
        record = {
            "candidate_a": labels[r],
            "candidate_b": labels[c],
            "reference_cosine": float(reference[r, c]),
            "test_cosine": float(test[r, c]),
            "change": float(delta[r, c]),
            "reference_band": reference_band,
            "test_band": test_band,
            "band_changed": reference_band != test_band,
        }
        pairs.append(record)
        if record["band_changed"]:
            band_changes.append(record)

    largest = max(pairs, key=lambda p: abs(p["change"])) if pairs else None
    return {
        "off_diagonal_pairs": len(pairs),
        "max_abs_offdiagonal_change": float(np.max(np.abs(off))) if off.size else 0.0,
        "rmse_offdiagonal_change": float(np.sqrt(np.mean(np.square(off)))) if off.size else 0.0,
        "median_abs_offdiagonal_change": float(np.median(np.abs(off))) if off.size else 0.0,
        "largest_change_pair": largest,
        "pairs_crossing_similarity_bands": len(band_changes),
        "band_crossings": band_changes,
        "pairs": pairs,
        "bands_are_descriptive_only": (
            "similarity bands label how many candidate pairs move between regimes; "
            "the project defines no pass/fail ambiguity threshold and none is invented here"
        ),
    }


# ---------------------------------------------------------------------------
# nearest-neighbour structure
# ---------------------------------------------------------------------------


def neighbour_ranking(cosines: np.ndarray, labels: list[str]) -> dict[str, list[str]]:
    """For each candidate, the other candidates ordered by decreasing similarity.

    Ties are broken by candidate label so the ranking is deterministic.
    """
    cosines = np.asarray(cosines, dtype=float)
    ranking: dict[str, list[str]] = {}
    for index, label in enumerate(labels):
        others = [
            (-float(cosines[index, other]), labels[other])
            for other in range(len(labels))
            if other != index
        ]
        others.sort()
        ranking[label] = [name for _, name in others]
    return ranking


def compare_rankings(
    reference: dict[str, list[str]], test: dict[str, list[str]], top_k: int = 3
) -> dict:
    """Compare nearest-confusable structure between two networks."""
    rows = []
    for label, reference_order in reference.items():
        test_order = test[label]
        reference_top = reference_order[:top_k]
        test_top = test_order[:top_k]
        overlap = len(set(reference_top) & set(test_top))
        inversions = sum(
            1
            for i in range(len(reference_order))
            for j in range(i + 1, len(reference_order))
            if test_order.index(reference_order[i]) > test_order.index(reference_order[j])
        )
        rows.append(
            {
                "candidate_id": label,
                "reference_most_confusable": reference_order[0],
                "test_most_confusable": test_order[0],
                "most_confusable_preserved": reference_order[0] == test_order[0],
                f"top_{top_k}_overlap": overlap,
                f"top_{top_k}_reference": "|".join(reference_top),
                f"top_{top_k}_test": "|".join(test_top),
                "rank_inversions": inversions,
                "ranking_identical": reference_order == test_order,
            }
        )
    preserved = sum(1 for r in rows if r["most_confusable_preserved"])
    overlaps = np.array([r[f"top_{top_k}_overlap"] for r in rows], dtype=float)
    inversions = np.array([r["rank_inversions"] for r in rows], dtype=float)
    return {
        "top_k": top_k,
        "candidates": len(rows),
        "most_confusable_preserved": preserved,
        "most_confusable_preserved_fraction": float(preserved / len(rows)) if rows else None,
        "mean_top_k_overlap": float(overlaps.mean()) if overlaps.size else None,
        "min_top_k_overlap": int(overlaps.min()) if overlaps.size else None,
        "total_rank_inversions": int(inversions.sum()),
        "candidates_with_identical_ranking": sum(1 for r in rows if r["ranking_identical"]),
        "per_candidate": rows,
    }


# ---------------------------------------------------------------------------
# observability diagnostics
# ---------------------------------------------------------------------------


def effective_rank(singular_values: np.ndarray) -> float:
    """Entropy-based effective rank, matching the epsilon-stability diagnostic."""
    values = np.asarray(singular_values, dtype=float)
    total = float(np.sum(values))
    if total <= 0.0 or not np.isfinite(total):
        return 0.0
    p = values / total
    p = p[p > 0.0]
    return float(np.exp(-np.sum(p * np.log(p))))


def condition_number(singular_values: np.ndarray) -> float:
    """Condition number, matching the epsilon-stability diagnostic."""
    values = np.asarray(singular_values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    max_s = float(np.max(values))
    min_s = float(np.min(values))
    if min_s <= 1e-12:
        return float("inf")
    return max_s / min_s


def svd_diagnostics(matrix: np.ndarray) -> dict:
    """Singular values plus rank/condition diagnostics for one matrix.

    ``numerical_rank`` uses NumPy's default tolerance. ``condition_number`` is
    reported as infinite when the smallest singular value is at or below the
    diagnostic's 1e-12 floor - which is exactly what a duplicated candidate
    column produces, so a rank-deficient matrix is flagged rather than given a
    misleading finite condition number.
    """
    matrix = np.asarray(matrix, dtype=float)
    _, singular_values, vt = np.linalg.svd(matrix, full_matrices=False)
    rank = int(np.linalg.matrix_rank(matrix))
    # The right singular vector of the smallest singular value names the
    # candidate combination that is least observable. Sign is fixed so the
    # largest-magnitude entry is positive, otherwise the vector is only defined
    # up to sign and the report would not be reproducible.
    weakest = np.asarray(vt[-1], dtype=float)
    if weakest[int(np.argmax(np.abs(weakest)))] < 0:
        weakest = -weakest
    return {
        "shape": [int(v) for v in matrix.shape],
        "singular_values": [float(v) for v in singular_values],
        "weakest_direction": [float(v) for v in weakest],
        "numerical_rank": rank,
        "full_rank": bool(rank == min(matrix.shape)),
        "rank_deficiency": int(min(matrix.shape) - rank),
        "effective_rank": effective_rank(singular_values),
        "condition_number": condition_number(singular_values),
        "max_singular_value": float(np.max(singular_values)) if singular_values.size else None,
        "min_singular_value": float(np.min(singular_values)) if singular_values.size else None,
    }


def compare_spectra(reference: dict, test: dict) -> dict:
    """Relative singular-value differences between two matrices."""
    ref_values = np.asarray(reference["singular_values"], dtype=float)
    test_values = np.asarray(test["singular_values"], dtype=float)
    count = min(ref_values.size, test_values.size)
    ref_values, test_values = ref_values[:count], test_values[:count]
    scale = float(ref_values.max()) if ref_values.size else 0.0
    with np.errstate(divide="ignore", invalid="ignore"):
        relative = np.where(ref_values > 0.0, np.abs(test_values - ref_values) / ref_values, np.nan)
    return {
        "compared_singular_values": int(count),
        "max_absolute_difference": float(np.max(np.abs(test_values - ref_values))) if count else None,
        "max_relative_difference": (
            float(np.nanmax(relative)) if count and np.any(np.isfinite(relative)) else None
        ),
        "max_difference_normalised_by_largest_singular_value": (
            float(np.max(np.abs(test_values - ref_values)) / scale) if scale > 0 else None
        ),
        "effective_rank_change": float(test["effective_rank"] - reference["effective_rank"]),
        "numerical_rank_change": int(test["numerical_rank"] - reference["numerical_rank"]),
        "reference_rank_deficiency": int(reference["rank_deficiency"]),
        "test_rank_deficiency": int(test["rank_deficiency"]),
    }
