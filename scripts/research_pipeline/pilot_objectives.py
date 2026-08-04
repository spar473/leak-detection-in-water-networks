"""Design objectives for the sensor-placement rejection pilot.

This module holds the pure numerical primitives only: whitening, the
amplitude-adjusted nearest-competitor distance, the two coherence statistics, and
the six-state averaged log-det. It deliberately imports nothing beyond numpy so
that both the placement strategies (``research_pipeline.sensor_placement``) and
the evaluation/ambiguity-map reporting can share one implementation without
pulling in matplotlib or the wider analysis stack.

Conventions used throughout:

``A_S``
    Sensitivity rows for a selected sensor subset, shape ``(m, n)``: ``m``
    sensors by ``n`` candidate leak nodes. Column ``j`` is the measured signature
    of a unit leak at node ``j``.

``R_S``
    Sensor noise covariance. This pilot is scoped to *independent* noise, so
    ``R_S`` is supplied as a scalar variance or a 1-D vector of per-sensor
    variances. A full 2-D covariance is accepted for the deferred correlated-noise
    track but is not exercised by the pilot.

``Sigma_x``
    Prior leak covariance, supplied as a scalar or 1-D vector of variances. It is
    a *scaling/regularisation* reference for the information objective, not a
    calibrated probability distribution over real leak occurrence.
"""

from __future__ import annotations

import numpy as np


def _noise_standard_deviation(noise_covariance, num_sensors: int) -> np.ndarray:
    """Return per-sensor standard deviations for a scalar or diagonal covariance."""
    values = np.asarray(noise_covariance, dtype=float)
    if values.ndim == 0:
        variances = np.full(num_sensors, float(values))
    elif values.ndim == 1:
        if values.size != num_sensors:
            raise ValueError(f"noise covariance diagonal must have length {num_sensors}; got {values.size}")
        variances = values
    else:
        raise ValueError("full 2-D noise covariance requires whiten_columns(..., allow_full=True)")
    if np.any(variances <= 0.0) or not np.all(np.isfinite(variances)):
        raise ValueError("noise variances must be finite and strictly positive")
    return np.sqrt(variances)


def whiten_columns(A_S: np.ndarray, noise_covariance, allow_full: bool = False) -> np.ndarray:
    """Return ``R_S^{-1/2} @ A_S``.

    After whitening, the noise is unit-isotropic, so plain Euclidean inner
    products on the returned columns are the ``R_S^{-1}``-weighted inner products
    of the originals. Every downstream objective operates on whitened columns.
    """
    A_S = np.asarray(A_S, dtype=float)
    if A_S.ndim != 2:
        raise ValueError(f"A_S must be two-dimensional; got shape {A_S.shape}")
    covariance = np.asarray(noise_covariance, dtype=float)
    if covariance.ndim == 2:
        if not allow_full:
            raise ValueError(
                "full 2-D noise covariance is out of scope for the independent-noise pilot; "
                "pass allow_full=True only for the deferred correlated-noise track"
            )
        # R^{-1/2} via symmetric eigendecomposition, valid for any SPD covariance.
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        if np.any(eigenvalues <= 0.0):
            raise ValueError("full noise covariance must be positive definite")
        inverse_root = eigenvectors @ np.diag(eigenvalues**-0.5) @ eigenvectors.T
        return inverse_root @ A_S
    standard_deviation = _noise_standard_deviation(covariance, A_S.shape[0])
    return A_S / standard_deviation[:, None]


def _directed_amplitude_adjusted_distance(a_j: np.ndarray, a_k: np.ndarray) -> float:
    """``min_{alpha >= 0} ||a_j - alpha * a_k||^2`` for already-whitened vectors.

    Closed form: the unconstrained optimum is ``alpha* = <a_j, a_k> / <a_k, a_k>``.
    Because a leak magnitude cannot be negative, ``alpha`` is clipped at zero, in
    which case the residual is simply ``||a_j||^2``. A zero ``a_k`` leaves the
    objective constant in ``alpha`` and yields the same fallback.
    """
    jj = float(np.dot(a_j, a_j))
    kk = float(np.dot(a_k, a_k))
    jk = float(np.dot(a_j, a_k))
    if kk <= 0.0 or jk <= 0.0:
        # alpha* would be non-positive (or undefined); the constrained optimum is alpha = 0.
        return max(jj, 0.0)
    return max(jj - (jk * jk) / kk, 0.0)


def compute_amplitude_adjusted_distance(a_j, a_k, noise_covariance=None) -> float:
    """Symmetric amplitude-optimised squared distance between two leak signatures.

    ``d2_jk = min(d2_{j->k}, d2_{k->j})`` where each directed term minimises over a
    non-negative amplitude scaling. This is the quantity a localiser actually has
    to separate: the naive equal-amplitude distance
    ``(a_j - a_k)^T R^-1 (a_j - a_k)`` implicitly assumes the two candidate leaks
    have identical magnitude, which the inverse solver never assumes, and so it
    reports two signatures as well-separated when one is merely a scaled copy of
    the other.

    ``noise_covariance`` may be omitted when the inputs are already whitened.
    """
    a_j = np.asarray(a_j, dtype=float).ravel()
    a_k = np.asarray(a_k, dtype=float).ravel()
    if a_j.shape != a_k.shape:
        raise ValueError(f"signatures must have equal length; got {a_j.shape} and {a_k.shape}")
    if noise_covariance is not None:
        standard_deviation = _noise_standard_deviation(noise_covariance, a_j.size)
        a_j = a_j / standard_deviation
        a_k = a_k / standard_deviation
    return min(
        _directed_amplitude_adjusted_distance(a_j, a_k),
        _directed_amplitude_adjusted_distance(a_k, a_j),
    )


def amplitude_adjusted_distance_matrix(A_whitened: np.ndarray, candidate_columns: list[int] | None = None) -> np.ndarray:
    """Pairwise amplitude-adjusted squared distances between candidate columns.

    Returns a symmetric matrix with zero diagonal, indexed positionally over
    ``candidate_columns`` (all columns when omitted).
    """
    A_whitened = np.asarray(A_whitened, dtype=float)
    columns = list(range(A_whitened.shape[1])) if candidate_columns is None else [int(c) for c in candidate_columns]
    signatures = A_whitened[:, columns]

    # Vectorised closed form: d2_{j->k} = ||a_j||^2 - max(0, <a_j, a_k>)^2 / ||a_k||^2.
    gram = signatures.T @ signatures
    norms_squared = np.diag(gram).copy()
    positive_inner = np.maximum(gram, 0.0)
    safe_norms = np.where(norms_squared > 0.0, norms_squared, 1.0)
    directed = norms_squared[:, None] - (positive_inner**2) / safe_norms[None, :]
    directed = np.where(norms_squared[None, :] > 0.0, directed, norms_squared[:, None])
    distances = np.minimum(directed, directed.T)
    np.fill_diagonal(distances, 0.0)
    return np.maximum(distances, 0.0)


def nearest_competitor_separation(A_whitened: np.ndarray, candidate_columns: list[int] | None = None) -> np.ndarray:
    """Per-candidate distance to its nearest competitor, ``g_j = min_{k != j} d2_jk``.

    Returns an array aligned with ``candidate_columns``. A candidate with a
    perfectly collinear competitor scores exactly zero.
    """
    distances = amplitude_adjusted_distance_matrix(A_whitened, candidate_columns)
    if distances.shape[0] < 2:
        return np.zeros(distances.shape[0], dtype=float)
    masked = distances + np.diag(np.full(distances.shape[0], np.inf))
    return np.min(masked, axis=1)


def nearest_competitor_index(A_whitened: np.ndarray, candidate_columns: list[int] | None = None) -> np.ndarray:
    """Positional index of each candidate's nearest competitor, for the ambiguity map."""
    distances = amplitude_adjusted_distance_matrix(A_whitened, candidate_columns)
    if distances.shape[0] < 2:
        return np.full(distances.shape[0], -1, dtype=int)
    masked = distances + np.diag(np.full(distances.shape[0], np.inf))
    return np.argmin(masked, axis=1).astype(int)


def coherence_statistics(A_S_whitened: np.ndarray, candidate_columns: list[int] | None = None, norm_tolerance: float = 1e-12) -> dict:
    """Mean-absolute and max-pairwise coherence of the whitened leak signatures.

    ``mean_absolute_coherence`` averages ``|<a_j, a_k>| / (||a_j|| ||a_k||)`` over
    all ordered pairs ``j != k``; ``max_pairwise_coherence`` is the textbook mutual
    coherence, the single worst pair. They are reported together because a mean
    hides the "most nodes are easy but two are near-identical" pathology that the
    max catches, and a max hides broad low-grade ambiguity that the mean catches.

    Columns whose whitened norm falls below ``norm_tolerance`` are *unobservable*
    under this sensor subset: their coherence is undefined, so they are excluded
    from both statistics and counted in ``n_unobservable_columns`` instead. Any
    caller selecting on coherence must penalise that count first, otherwise
    blinding a candidate entirely would score as an improvement.
    """
    A_S_whitened = np.asarray(A_S_whitened, dtype=float)
    columns = list(range(A_S_whitened.shape[1])) if candidate_columns is None else [int(c) for c in candidate_columns]
    signatures = A_S_whitened[:, columns]

    norms = np.linalg.norm(signatures, axis=0)
    observable = norms > float(norm_tolerance)
    n_unobservable = int(np.count_nonzero(~observable))
    usable = signatures[:, observable]
    usable_norms = norms[observable]

    if usable.shape[1] < 2:
        return {
            "mean_absolute_coherence": float("nan"),
            "max_pairwise_coherence": float("nan"),
            "n_unobservable_columns": n_unobservable,
            "n_observable_columns": int(usable.shape[1]),
        }

    normalised = usable / usable_norms[None, :]
    gram = np.abs(normalised.T @ normalised)
    off_diagonal = gram[~np.eye(gram.shape[0], dtype=bool)]
    return {
        "mean_absolute_coherence": float(np.mean(off_diagonal)),
        "max_pairwise_coherence": float(np.max(off_diagonal)),
        "n_unobservable_columns": n_unobservable,
        "n_observable_columns": int(usable.shape[1]),
    }


def logdet_information(
    A_S: np.ndarray,
    noise_covariance,
    prior_variance,
    candidate_columns: list[int] | None = None,
) -> float:
    """``log det[I + Sigma_x^(1/2) A_S^T R_S^-1 A_S Sigma_x^(1/2)]`` for one state.

    Computed through the singular values of ``M = R_S^(-1/2) A_S Sigma_x^(1/2)`` as
    ``sum_i log(1 + s_i^2)``. By Sylvester's determinant identity this is exactly
    the ``n x n`` expression above, but it is evaluated on the ``m x m`` side
    (``m`` sensors, typically 12, versus ``n`` candidates, typically 44), which is
    both cheaper and far better conditioned.

    The quantity is finite for every subset, including the underdetermined
    ``m < n`` regime where ``det(A^T A)`` is identically zero.

    Note on duplicated sensors: a repeated row makes ``M`` row-rank-deficient and
    so contributes a zero singular value, but it does *not* leave the objective
    unchanged. Under independent noise the information matrix gains another
    ``a a^T`` term, i.e. two noisy measurements of the same quantity average down
    that direction's variance, so the remaining singular values grow. A redundant
    sensor therefore earns a strictly smaller marginal gain than an independent
    one rather than exactly zero, and any redundancy diagnostic must be read that
    way.
    """
    A_S = np.asarray(A_S, dtype=float)
    columns = list(range(A_S.shape[1])) if candidate_columns is None else [int(c) for c in candidate_columns]
    if A_S.shape[0] == 0 or not columns:
        return 0.0

    whitened = whiten_columns(A_S[:, columns], noise_covariance)
    prior = np.asarray(prior_variance, dtype=float)
    if prior.ndim == 0:
        prior_root = np.full(len(columns), np.sqrt(float(prior)))
    elif prior.ndim == 1:
        if prior.size != len(columns):
            raise ValueError(f"prior variance must have length {len(columns)}; got {prior.size}")
        prior_root = np.sqrt(prior)
    else:
        raise ValueError("prior variance must be a scalar or a 1-D vector of variances")
    if np.any(prior_root <= 0.0) or not np.all(np.isfinite(prior_root)):
        raise ValueError("prior variances must be finite and strictly positive")

    scaled = whitened * prior_root[None, :]
    singular_values = np.linalg.svd(scaled, compute_uv=False)
    return float(np.sum(np.log1p(singular_values**2)))


def averaged_logdet_information(
    A_states: list[np.ndarray],
    sensors: list[int],
    noise_covariance,
    prior_variance,
    candidate_columns: list[int] | None = None,
) -> float:
    """Six-state averaged log-det objective ``f(S)``.

    Averaging over the design partition is mandatory for this pilot: a single
    hydraulic state would select a layout tuned to one operating point, and any
    conclusion drawn from it would be about that state rather than about D-optimal
    placement. There is no single-state variant here by design.
    """
    sensors = [int(s) for s in sensors]
    if not A_states:
        raise ValueError("at least one design state is required")
    if not sensors:
        return 0.0
    scores = [
        logdet_information(np.asarray(state, dtype=float)[sensors, :], noise_covariance, prior_variance, candidate_columns)
        for state in A_states
    ]
    return float(np.mean(scores))


def averaged_coherence_statistics(
    A_states: list[np.ndarray],
    sensors: list[int],
    noise_covariance,
    candidate_columns: list[int] | None = None,
) -> dict:
    """Design-partition average of both coherence statistics for a sensor subset."""
    sensors = [int(s) for s in sensors]
    if not A_states:
        raise ValueError("at least one design state is required")
    if not sensors:
        return {
            "mean_absolute_coherence": float("nan"),
            "max_pairwise_coherence": float("nan"),
            "n_unobservable_columns": 0,
            "n_observable_columns": 0,
        }

    per_state = []
    for state in A_states:
        whitened = whiten_columns(np.asarray(state, dtype=float)[sensors, :], noise_covariance)
        per_state.append(coherence_statistics(whitened, candidate_columns))
    return {
        "mean_absolute_coherence": float(np.mean([s["mean_absolute_coherence"] for s in per_state])),
        "max_pairwise_coherence": float(np.mean([s["max_pairwise_coherence"] for s in per_state])),
        "n_unobservable_columns": int(np.max([s["n_unobservable_columns"] for s in per_state])),
        "n_observable_columns": int(np.min([s["n_observable_columns"] for s in per_state])),
    }


def averaged_signature_energy(
    A_states: list[np.ndarray],
    sensors: list[int],
    noise_covariance,
    candidate_columns: list[int] | None = None,
) -> float:
    """Total whitened signature energy, averaged over states.

    Used only as a deterministic tie-breaker for the coherence objectives, which
    are exactly degenerate at one sensor (every pair of one-dimensional signatures
    has coherence 1). Preferring stronger signatures among equally coherent sets
    is a defensible way to break that tie; leaving it to node ordering is not.
    """
    sensors = [int(s) for s in sensors]
    if not sensors or not A_states:
        return 0.0
    totals = []
    for state in A_states:
        whitened = whiten_columns(np.asarray(state, dtype=float)[sensors, :], noise_covariance)
        columns = list(range(whitened.shape[1])) if candidate_columns is None else [int(c) for c in candidate_columns]
        totals.append(float(np.sum(whitened[:, columns] ** 2)))
    return float(np.mean(totals))


def default_separation_scale(
    A_states: list[np.ndarray],
    sensor_candidates: list[int],
    noise_covariance,
    candidate_columns: list[int] | None = None,
) -> float:
    """Placement-independent reference scale for ``g_j``, so ``tau`` is dimensionless.

    Whitened separations carry units of ``(signal / noise)^2`` and are therefore
    enormous in absolute terms -- of order ``1e14`` at a 1e-4 m noise level. Left
    unnormalised, every plausible ``tau`` is negligible against that scale and the
    soft-min silently degenerates into a hard min, making the hyperparameter inert.

    The reference is the median *positive* nearest-competitor separation under the
    all-candidates layout, averaged over the design partition. It depends only on
    the candidate set and the noise model, never on the layout being scored, so it
    cannot leak the objective back into its own normalisation.
    """
    sensor_candidates = [int(s) for s in sensor_candidates]
    if not A_states or not sensor_candidates:
        return 1.0
    medians = []
    for state in A_states:
        whitened = whiten_columns(np.asarray(state, dtype=float)[sensor_candidates, :], noise_covariance)
        separations = nearest_competitor_separation(whitened, candidate_columns)
        positive = separations[np.isfinite(separations) & (separations > 0.0)]
        if positive.size:
            medians.append(float(np.median(positive)))
    if not medians:
        return 1.0
    return float(max(np.mean(medians), 1e-30))


def averaged_soft_min_separation(
    A_states: list[np.ndarray],
    sensors: list[int],
    noise_covariance,
    tau: float,
    candidate_columns: list[int] | None = None,
    separation_scale: float | None = None,
) -> float:
    """Design-partition average of the soft-min nearest-competitor separation.

    ``separation_scale`` divides every ``g_j`` before the soft-min so that ``tau``
    is expressed on a normalised scale and therefore transfers between selection
    runs with different signal magnitudes. The returned value is rescaled back to
    the original units so it stays comparable with raw separations.
    """
    sensors = [int(s) for s in sensors]
    if not A_states:
        raise ValueError("at least one design state is required")
    if not sensors:
        return 0.0
    scale = 1.0 if separation_scale is None else max(float(separation_scale), 1e-30)
    scores = []
    for state in A_states:
        whitened = whiten_columns(np.asarray(state, dtype=float)[sensors, :], noise_covariance)
        separations = nearest_competitor_separation(whitened, candidate_columns)
        scores.append(soft_min(separations / scale, tau) * scale)
    return float(np.mean(scores))


def soft_min(values: np.ndarray, tau: float) -> float:
    """Smooth minimum ``-tau * log(sum(exp(-g_j / tau)))``.

    As ``tau -> 0`` this approaches ``min(values)``; larger ``tau`` spreads credit
    across all near-worst candidates instead of only the single worst one. The
    computation is shifted by the true minimum for numerical stability, which
    leaves the result unchanged.
    """
    values = np.asarray(values, dtype=float).ravel()
    if values.size == 0:
        return 0.0
    tau = float(tau)
    if tau <= 0.0:
        return float(np.min(values))
    shift = float(np.min(values))
    shifted = (values - shift) / tau
    return float(shift - tau * np.log(np.sum(np.exp(-shifted))))
