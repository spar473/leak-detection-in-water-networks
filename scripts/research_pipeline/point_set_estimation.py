"""Point-versus-set estimation: score contract, precompute layer, and metrics.

This module is an *evaluation layer*. It contains no solver, no placement
objective, and no regularisation search that touches anything outside the design
partition. Every function here is a pure function of a stored score vector, a
precomputed distance matrix, or a precomputed ambiguity structure, so a metric
definition can be changed and every table regenerated without re-running a single
inversion.

The score contract
------------------
Every estimator emits the same object: a non-negative score over the leak
candidate set, higher = more leak-like. Three readouts are then *derived* rather
than separately computed::

    s  ->  point estimate   n_hat = argmax s      (with a seeded tie-break)
       ->  ranked list      nodes by descending s
       ->  set estimate     S = a rule applied to s

Point estimation is therefore the k=1 special case of set estimation, and the
comparison is within-object rather than between-experiment: no confound from
different runs, seeds, or solver states.

Tie-breaking
------------
The sensitivity columns of this network are strongly collinear, so near-ties and
exact ties are common; non-negative estimators (NNLS, LASSO) return whole blocks
of exact zeros. ``np.argmax`` would silently return the lowest index and bias
every result toward low-numbered nodes. :func:`ranked_order_with_tiebreak`
therefore applies a uniformly random permutation before a stable descending sort,
which breaks ties uniformly at random, and reports tie multiplicity so a run can
state how often it fired.

Ambiguity structure
-------------------
Three constructions are provided, deliberately, because they disagree:

``single_linkage_families``
    The repository's existing construction (connected components of the
    thresholded cosine graph). Retained for continuity, but on this network it
    chains into one component covering most of the candidate set and is reported
    only as a *degeneracy diagnostic*, never as a performance ceiling.

``complete_linkage_families``
    A greedy clique partition of the same thresholded graph. Every member is
    within threshold of every other member, so it cannot chain.

``separability_sets``
    The primary ceiling. Two candidates are confusable when their
    amplitude-adjusted separation, scaled by the actual leak magnitude, is below
    the two-point discrimination distance for a declared pairwise error rate.
    Unlike the cosine constructions this is noise-aware and magnitude-dependent,
    which is what makes it a defensible statement about what *any* estimator
    could achieve from this sensor set rather than a statement about raw column
    geometry.
"""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components, shortest_path
from scipy.stats import norm

from research_pipeline.pilot_objectives import amplitude_adjusted_distance_matrix

#: Estimators that satisfy the score contract. ``nnls_bvls`` and
#: ``nearest_signature`` are the two localisation solvers already carried by the
#: placement pilot; ``ridge`` and ``lasso`` are added here so the comparison spans
#: an unconstrained, a non-negative, and a sparse estimator. ``oracle_ml`` is not a
#: deployable method and not a ceiling -- see :func:`_score_oracle_ml` -- it is a
#: linear-model reference whose *failure* measures linearisation and model-mismatch
#: error.
SCORE_METHODS: tuple[str, ...] = ("nnls_bvls", "nearest_signature", "ridge", "lasso", "oracle_ml")

#: Methods that consume privileged information and may never be reported as
#: deployable performance.
ORACLE_METHODS: frozenset[str] = frozenset({"oracle_ml"})

#: Methods whose scores are a magnitude estimate (so cumulative-mass set rules are
#: meaningful) rather than an unnormalised fit statistic.
MASS_LIKE_METHODS: frozenset[str] = frozenset({"nnls_bvls", "ridge", "lasso"})

#: Pairwise error rate defining the separability ceiling. Two signatures separated
#: by ``q * d`` after whitening are confused by an optimal two-point test with
#: probability ``Phi(-q * d / 2)``; setting that to ``alpha`` gives the critical
#: distance below.
SEPARABILITY_ALPHA: float = 0.05

#: Solver routes. ``v1`` is the shipped path and reproduces the existing packages
#: byte for byte; ``repaired`` swaps the two numerically unsound routes for ones
#: that solve the *same* optimisation problems without an escape hatch. The
#: estimators, their objectives, and their feasible sets are identical between the
#: two variants -- only the algorithm that reaches the optimum differs, which is
#: what makes the pair a controlled comparison rather than two different studies.
SOLVER_VARIANTS: tuple[str, ...] = ("v1", "repaired")

SOLVER_VARIANT_NOTE: dict[str, str] = {
    "v1": (
        "NNLS via scipy.optimize.nnls with a documented fallback to BVLS on the same [0, inf) box; "
        "LASSO via sklearn coordinate descent at a finite iteration cap."
    ),
    "repaired": (
        "NNLS via BVLS on [0, inf) for every row -- identical feasible set and identical objective, "
        "no fallback branch, so the estimator label is true of every solve. LASSO via a LARS-warm-started "
        "Lawson-Hanson active-set solve of the penalised normal equations, using a rank-revealing "
        "pseudo-inverse on the active block; identical objective to the coordinate-descent route, "
        "solved to the KKT conditions instead of to an iteration cap."
    ),
}

#: Relative stationarity tolerance below which a penalised solve counts as
#: converged. Applied identically to both variants so the before/after convergence
#: rates are measured against one definition rather than against each solver's own.
KKT_TOLERANCE: float = 1e-6


def separability_critical_distance(alpha: float = SEPARABILITY_ALPHA) -> float:
    """Amplitude-scaled distance at which an optimal two-point test errs at ``alpha``."""
    if not 0.0 < alpha < 0.5:
        raise ValueError(f"alpha must lie in (0, 0.5); got {alpha}")
    return float(2.0 * norm.isf(alpha))


# --- precompute layer --------------------------------------------------------


def build_distance_matrices(graph: nx.Graph, node_ids: list[int]) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(D_hop, D_len)`` over ``node_ids``.

    ``D_hop`` counts pipes, ``D_len`` sums pipe length in metres using the edge
    ``weight`` attribute. Both are dense, symmetric, zero-diagonal, and finite on a
    connected graph; a non-finite entry means the graph is disconnected and is
    surfaced by :func:`assert_distance_contract` rather than silently propagated.
    """
    order = [int(node) for node in node_ids]
    position = {node: index for index, node in enumerate(order)}
    size = len(order)

    hop_adjacency = np.zeros((size, size), dtype=float)
    length_adjacency = np.zeros((size, size), dtype=float)
    for source, target, data in graph.edges(data=True):
        if int(source) not in position or int(target) not in position:
            continue
        i, j = position[int(source)], position[int(target)]
        weight = float(data.get("weight", 1.0))
        hop_adjacency[i, j] = hop_adjacency[j, i] = 1.0
        # Parallel/duplicate edges keep the shorter pipe, which is the one a crew
        # would actually walk between the two nodes.
        existing = length_adjacency[i, j]
        length_adjacency[i, j] = length_adjacency[j, i] = weight if existing == 0.0 else min(existing, weight)

    hop = shortest_path(hop_adjacency, method="D", unweighted=True, directed=False)
    length = shortest_path(length_adjacency, method="D", directed=False)
    return np.asarray(hop, dtype=float), np.asarray(length, dtype=float)


def assert_distance_contract(distances: np.ndarray, name: str) -> None:
    """Fail loudly on an asymmetric, non-zero-diagonal, or disconnected matrix."""
    if distances.ndim != 2 or distances.shape[0] != distances.shape[1]:
        raise ValueError(f"{name} must be square; got shape {distances.shape}")
    if not np.allclose(distances, distances.T, equal_nan=True):
        raise ValueError(f"{name} is not symmetric")
    if not np.allclose(np.diag(distances), 0.0):
        raise ValueError(f"{name} has a non-zero diagonal")
    if not np.all(np.isfinite(distances)):
        raise ValueError(f"{name} contains non-finite entries; the pipe graph is disconnected")


def incident_length_lookup(graph: nx.Graph, node_ids: list[int]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(edge_ends, edge_lengths, node_positions)`` for survey-burden costing.

    ``edge_ends`` is an ``(n_edges, 2)`` array of positional node indices and
    ``edge_lengths`` the matching pipe lengths in metres, so the burden of a
    candidate set is a single vectorised membership test.
    """
    order = [int(node) for node in node_ids]
    position = {node: index for index, node in enumerate(order)}
    ends: list[tuple[int, int]] = []
    lengths: list[float] = []
    for source, target, data in graph.edges(data=True):
        if int(source) not in position or int(target) not in position:
            continue
        ends.append((position[int(source)], position[int(target)]))
        lengths.append(float(data.get("weight", 1.0)))
    return (
        np.asarray(ends, dtype=int).reshape(-1, 2),
        np.asarray(lengths, dtype=float),
        np.asarray(range(len(order)), dtype=int),
    )


# --- ambiguity structure -----------------------------------------------------


def _threshold_graph(A_S: np.ndarray, threshold: float) -> np.ndarray:
    """Boolean adjacency of columns whose normalised cosine similarity >= threshold."""
    columns = np.asarray(A_S, dtype=float)
    norms = np.linalg.norm(columns, axis=0)
    safe = np.where(norms > 1e-15, norms, 1.0)
    normalised = columns / safe
    similarity = np.clip(normalised.T @ normalised, -1.0, 1.0)
    similarity[norms <= 1e-15, :] = 0.0
    similarity[:, norms <= 1e-15] = 0.0
    adjacency = similarity >= float(threshold)
    np.fill_diagonal(adjacency, True)
    return adjacency


def single_linkage_families(A_S: np.ndarray, threshold: float = 0.98) -> np.ndarray:
    """Connected components of the thresholded cosine graph; returns a label per column.

    This is the repository's existing ``metrics.ambiguity.ambiguity_families``
    construction expressed as a label vector. It is single-linkage and therefore
    chains: two columns land in one family if a path of pairwise-similar columns
    connects them, however dissimilar the endpoints are. Reported as a diagnostic.
    """
    adjacency = _threshold_graph(A_S, threshold)
    _, labels = connected_components(adjacency, directed=False)
    return np.asarray(labels, dtype=int)


def complete_linkage_families(A_S: np.ndarray, threshold: float = 0.98) -> np.ndarray:
    """Greedy clique partition of the thresholded cosine graph; returns a label per column.

    Every member of a returned family is within ``threshold`` of *every* other
    member, so the chaining failure of single linkage cannot occur. The partition
    is greedy (exact minimum clique cover is NP-hard) but deterministic: seeds are
    taken in order of descending unassigned degree, ties broken by column index.
    """
    adjacency = _threshold_graph(A_S, threshold)
    size = adjacency.shape[0]
    labels = np.full(size, -1, dtype=int)
    next_label = 0
    while True:
        unassigned = np.flatnonzero(labels < 0)
        if unassigned.size == 0:
            break
        sub_degree = adjacency[np.ix_(unassigned, unassigned)].sum(axis=1)
        seed = int(unassigned[int(np.argmax(sub_degree))])
        clique = [seed]
        for candidate in unassigned:
            candidate = int(candidate)
            if candidate == seed:
                continue
            if all(adjacency[candidate, member] for member in clique):
                clique.append(candidate)
        labels[clique] = next_label
        next_label += 1
    return labels


def family_sizes(labels: np.ndarray) -> np.ndarray:
    """Per-column family size implied by a label vector."""
    labels = np.asarray(labels, dtype=int)
    counts = np.bincount(labels)
    return counts[labels]


def family_diameters(labels: np.ndarray, distances: np.ndarray) -> dict[int, float]:
    """Maximum pairwise distance inside each family, in the units of ``distances``."""
    labels = np.asarray(labels, dtype=int)
    diameters: dict[int, float] = {}
    for label in np.unique(labels):
        members = np.flatnonzero(labels == label)
        if members.size < 2:
            diameters[int(label)] = 0.0
            continue
        block = distances[np.ix_(members, members)]
        diameters[int(label)] = float(np.max(block))
    return diameters


def separability_matrix(A_whitened: np.ndarray, candidate_columns: list[int]) -> np.ndarray:
    """Amplitude-adjusted separation ``d_jk`` (not squared) between candidate columns."""
    squared = amplitude_adjusted_distance_matrix(A_whitened, candidate_columns)
    return np.sqrt(np.maximum(squared, 0.0))


def separability_sets(
    distances: np.ndarray,
    magnitude: float,
    alpha: float = SEPARABILITY_ALPHA,
) -> np.ndarray:
    """Boolean ``(n_candidates, n_candidates)`` mask of pairs confusable at ``magnitude``.

    Entry ``[j, k]`` is True when a leak of size ``magnitude`` at ``j`` cannot be
    told apart from one at ``k`` by *any* estimator at better than an ``alpha``
    pairwise error rate. The diagonal is True by construction.
    """
    critical = separability_critical_distance(alpha)
    scaled = float(magnitude) * np.asarray(distances, dtype=float)
    mask = scaled < critical
    np.fill_diagonal(mask, True)
    return mask


# --- score contract ----------------------------------------------------------


@dataclass(frozen=True)
class ScoreConfig:
    """Estimator hyperparameters. Selected on the design partition, then frozen.

    ``ridge_alpha_relative`` is expressed as a fraction of ``trace(A^T A) / n``
    rather than as an absolute penalty. Head sensitivities on this network give a
    gram trace of order 1e5, so an absolute alpha is not portable across states,
    magnitudes, or networks, and a grid chosen on one state would silently
    over-regularise on another.
    """

    noise_sd: float = 1e-4
    ridge_alpha_relative: float = 1e-3
    lasso_alpha: float = 1e-10
    lasso_max_iter: int = 50000
    lasso_tol: float = 1e-7
    column_scaling: str = "raw"
    solver_variant: str = "v1"
    lasso_active_set_rounds: int = 200
    lasso_rcond: float = 1e-12

    def as_dict(self) -> dict:
        return {
            "noise_sd_m": float(self.noise_sd),
            "ridge_alpha_relative": float(self.ridge_alpha_relative),
            "ridge_alpha_basis": "fraction of trace(A_S^T A_S) / n_candidates",
            "lasso_alpha": float(self.lasso_alpha),
            "lasso_max_iter": int(self.lasso_max_iter),
            "lasso_tol": float(self.lasso_tol),
            "lasso_non_negative": True,
            "ridge_non_negative": False,
            "column_scaling": str(self.column_scaling),
            "column_scaling_note": (
                "'raw' penalises every column equally in physical units; 'unit' fits on unit-norm "
                "columns and unscales the coefficients afterwards, giving the penalised estimators "
                "the scale-invariance nearest-signature has by construction. Applies to nnls_bvls, "
                "ridge and lasso only: nearest-signature is already scale-free and the matched "
                "filter is defined on physical magnitude."
            ),
            "solver_variant": str(self.solver_variant),
            "solver_variant_note": SOLVER_VARIANT_NOTE[str(self.solver_variant)],
            "lasso_active_set_rounds": int(self.lasso_active_set_rounds),
            "lasso_rcond": float(self.lasso_rcond),
            "kkt_tolerance": float(KKT_TOLERANCE),
        }


def scale_columns(A_S: np.ndarray, mode: str) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(A_fit, norms)`` for the requested column-scaling mode.

    Column norms on this network span four orders of magnitude, so a penalty
    applied in physical units is not neutral between candidates: it shrinks the
    weak-column nodes hardest. ``mode='unit'`` removes that asymmetry from the
    *fit*; the caller divides the recovered coefficients by ``norms`` to return to
    physical leak magnitudes.
    """
    A_S = np.asarray(A_S, dtype=float)
    norms = np.linalg.norm(A_S, axis=0)
    safe = np.where(norms > 0.0, norms, 1.0)
    if mode == "raw":
        return A_S, np.ones_like(safe)
    if mode == "unit":
        return A_S / safe, safe
    raise ValueError(f"unknown column_scaling mode: {mode}")


def _score_ridge(A_S: np.ndarray, Y: np.ndarray, alpha_relative: float) -> np.ndarray:
    """Closed-form Tikhonov estimate, scored by absolute magnitude.

    Ridge is signed, so the score is ``|q_hat|``. The linear map is formed once and
    applied to the whole observation block, which is what keeps the sweep in
    seconds rather than minutes.
    """
    gram = A_S.T @ A_S
    alpha = float(alpha_relative) * float(np.trace(gram)) / gram.shape[0]
    regularised = gram + alpha * np.eye(gram.shape[0])
    mapping = np.linalg.solve(regularised, A_S.T)
    return np.abs(Y @ mapping.T)


def _score_lasso(A_S: np.ndarray, Y: np.ndarray, config: ScoreConfig) -> tuple[np.ndarray, int]:
    """Non-negative LASSO estimate, scored by magnitude.

    Non-negativity is imposed because a leak magnitude cannot be negative and
    because it makes the sparse estimator directly comparable to NNLS. Exact zeros
    are legitimate scores of zero, not missing values; they are the reason the
    seeded tie-break in :func:`ranked_order_with_tiebreak` is mandatory for this
    method.

    Coordinate descent on these near-collinear columns does not always reach the
    duality-gap tolerance inside the iteration cap. Those rows are counted and
    returned rather than left as a swallowed warning, so the run report can state
    the non-convergence rate instead of implying every solve was clean.
    """
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import Lasso

    model = Lasso(
        alpha=float(config.lasso_alpha),
        fit_intercept=False,
        positive=True,
        max_iter=int(config.lasso_max_iter),
        tol=float(config.lasso_tol),
        warm_start=True,
    )
    estimates = np.empty((Y.shape[0], A_S.shape[1]), dtype=float)
    n_unconverged = 0
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        for index, row in enumerate(Y):
            before = len(caught)
            model.fit(A_S, row)
            estimates[index] = model.coef_
            if len(caught) > before:
                n_unconverged += 1
    return np.abs(estimates), n_unconverged


def lasso_kkt_violation(A_S: np.ndarray, Y: np.ndarray, X: np.ndarray, alpha: float) -> np.ndarray:
    """Relative stationarity residual of a non-negative LASSO fit, per row.

    Convergence has to be judged by a criterion that belongs to the *problem*
    rather than to the solver, or a before/after comparison measures nothing:
    coordinate descent reports a duality gap, LARS reports nothing at all because
    it terminates on a path event instead of a tolerance, and the two are not
    commensurable. The KKT conditions of

        min_x  (1 / 2n) ||A x - y||^2 + alpha ||x||_1,   x >= 0

    are checked here instead, which both solvers are equally obliged to satisfy.
    With ``g = A^T (A x - y) / n``, stationarity requires ``g_j + alpha = 0`` on the
    support and ``g_j + alpha >= 0`` off it. The residual is divided by the natural
    scale of that condition so the number is comparable across column
    parameterisations, whose gradients differ by four orders of magnitude.
    """
    A_S = np.asarray(A_S, dtype=float)
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    X = np.atleast_2d(np.asarray(X, dtype=float))
    n_samples = A_S.shape[0]

    gradient = (X @ A_S.T - Y) @ A_S / float(n_samples)
    condition = gradient + float(alpha)
    support = X > 0.0

    on_support = np.where(support, np.abs(condition), 0.0).max(axis=1)
    off_support = np.where(support, 0.0, np.maximum(-condition, 0.0)).max(axis=1)
    scale = np.maximum(float(alpha), np.abs(Y @ A_S).max(axis=1) / float(n_samples))
    scale = np.where(scale > 0.0, scale, 1.0)
    return np.maximum(on_support, off_support) / scale


def _score_nnls_bvls_exact(A_S: np.ndarray, Y: np.ndarray) -> tuple[np.ndarray, int]:
    """Non-negative least squares by bounded least squares, on every row.

    Same objective and same ``[0, inf)`` feasible set as ``scipy.optimize.nnls``;
    only the algorithm differs. The audit in ``BVLS_AUDIT.md`` establishes the two
    facts that make this the repair rather than a bigger iteration cap: the
    active-set cycling that trips ``nnls`` on these near-collinear columns is not
    removed by raising ``maxiter``, and BVLS has no failure branch to fall out of.
    The fallback count is returned as a constant zero because there is nothing left
    to fall back *to* -- which is the point, and is what makes the ``nnls_bvls``
    row label true of 100% of its solves rather than 18% of them.
    """
    from scipy.optimize import lsq_linear

    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    estimates = np.empty((Y.shape[0], A_S.shape[1]), dtype=float)
    for index, row in enumerate(Y):
        estimates[index] = lsq_linear(A_S, row, bounds=(0.0, np.inf), method="bvls").x
    return np.abs(estimates), 0


def _score_lasso_lars_only(A_S: np.ndarray, Y: np.ndarray, config: ScoreConfig) -> tuple[np.ndarray, int]:
    """Non-negative LASSO by the least-angle path alone, with no refinement.

    Retained as a *measured* intermediate rather than as the repair. sklearn
    documents that under ``positive=True`` the LARS-Lasso coefficients agree with
    the coordinate-descent solution only down to the smallest alpha the stepwise
    path actually reaches; below that point it returns the last path iterate, which
    is not the solution at the requested penalty. On these columns the path
    terminates early -- it drops collinear regressors to keep the active set
    invertible -- so a requested alpha far under the termination point comes back
    with a stationarity residual of order 1e4. That is exactly what the KKT test
    below reports, and it is why :func:`_score_lasso_repaired` does not stop here.
    """
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LassoLars

    model = LassoLars(alpha=float(config.lasso_alpha), fit_intercept=False, positive=True, fit_path=False)
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    estimates = np.empty((Y.shape[0], A_S.shape[1]), dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        for index, row in enumerate(Y):
            model.fit(A_S, row)
            estimates[index] = np.asarray(model.coef_, dtype=float).ravel()

    estimates = np.maximum(estimates, 0.0)
    violation = lasso_kkt_violation(A_S, Y, estimates, config.lasso_alpha)
    return estimates, int(np.count_nonzero(violation > KKT_TOLERANCE))


def _score_lasso_repaired(
    A_S: np.ndarray,
    Y: np.ndarray,
    config: ScoreConfig,
    diagnostics: dict | None = None,
) -> tuple[np.ndarray, int]:
    """Non-negative LASSO solved to the KKT conditions, via an active-set method.

    Under ``x >= 0`` the l1 penalty is *linear*, so the whole objective

        min_x  (1 / 2n) ||A x - y||^2 + alpha 1^T x,   x >= 0

    is a convex quadratic on a box, and the classical Lawson-Hanson active-set
    iteration solves it exactly on the penalised normal equations ``G x = c`` with
    ``G = A^T A / n`` and ``c = A^T y / n - alpha``. Two details make it reliable
    on this network where the off-the-shelf routes are not:

    * The support is warm-started from the LARS path, which is what the repair
      brief asks for and is a genuinely good starting set -- LARS drops collinear
      regressors precisely to keep the active block invertible. The refinement
      then fixes the one thing LARS gets wrong here, its inexactness below the
      smallest alpha the path reaches.
    * The active block is solved by ``lstsq`` with an explicit ``rcond``, not by
      ``solve``. ``A^T A`` has a condition number of order 1e25 in the raw
      parameterisation; a plain solve on a degenerate active set is what raises
      ``Matrix is singular`` inside ``scipy.optimize.nnls`` in the first place, and
      a rank-revealing pseudo-inverse simply does not have that failure mode.

    Every row takes the same two-stage path except when the LARS stage itself
    raises, which is guarded and counted -- see ``diagnostics`` below. Rows that
    exhaust ``max_rounds`` without satisfying the KKT test are returned and
    counted, never dropped.

    **The warm start is not merely an accelerator.** Measured over 1452 rows of
    the eight-cell matrix, the LARS-started and empty-started refinements reach
    the *identical objective value* on 1441 of them and still disagree about the
    support on 49% and about the top-1 candidate on 20%. Both are KKT-valid
    throughout. That is the same non-uniqueness Phase 2B established for NNLS: the
    penalised objective has a face of optima here, and the starting support
    selects which point of it the active set walks to. On the remaining 11 rows
    the objectives differ by at most ``3.6e-4`` relative, with the empty start
    better on 9 and the LARS start on 2. So the warm start is a *selection rule*,
    and swapping it is a change of estimator rather than of speed -- which is why
    it is kept, and why the rows where it fails are counted rather than absorbed.

    ``diagnostics``, when supplied, receives ``n_warm_start_failures``: rows where
    ``sklearn``'s LARS path raised and the refinement had to start from an empty
    support instead. This is a genuine defect in the third-party solver, not in
    the objective -- ``lars_path`` desynchronises its active-set bookkeeping on
    this network's near-duplicate columns and raises
    ``ValueError: shapes (12, k) and (k-1,) not aligned``. Measured rate: **1 row
    in 24,552** on the validated Jacobian. The refinement still certifies its
    answer against the KKT conditions, so an affected row is solved, not guessed.
    """
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LassoLars

    A_S = np.asarray(A_S, dtype=float)
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    n_samples, n_candidates = A_S.shape
    alpha = float(config.lasso_alpha)

    gram = A_S.T @ A_S / float(n_samples)
    warm = LassoLars(alpha=alpha, fit_intercept=False, positive=True, fit_path=False)
    estimates = np.zeros((Y.shape[0], n_candidates), dtype=float)

    warm_start_failures = 0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        for index, row in enumerate(Y):
            linear = A_S.T @ row / float(n_samples) - alpha
            try:
                warm.fit(A_S, row)
                support = np.asarray(warm.coef_, dtype=float).ravel() > 0.0
            except (ValueError, np.linalg.LinAlgError):
                # sklearn's LARS path can desynchronise its own active-set
                # bookkeeping on near-duplicate columns and raise on the shape of
                # an intermediate product. The refinement below is a complete
                # solver in its own right -- it admits candidates on dual
                # feasibility until the KKT conditions hold -- so an empty support
                # is a valid start. It is a *different* start, and therefore
                # potentially a different point of the optimal face, which is why
                # it is counted rather than silently substituted.
                warm_start_failures += 1
                support = np.zeros(n_candidates, dtype=bool)

            x = np.zeros(n_candidates, dtype=float)
            for _ in range(int(config.lasso_active_set_rounds)):
                # Solve on the current support, retiring any coefficient the solve
                # pushes negative. This inner loop is the non-negativity projection;
                # it strictly shrinks the support, so it cannot spin.
                while support.any():
                    block, *_ = np.linalg.lstsq(
                        gram[np.ix_(support, support)], linear[support], rcond=config.lasso_rcond
                    )
                    if np.all(block >= 0.0):
                        break
                    support[np.flatnonzero(support)[int(np.argmin(block))]] = False
                x = np.zeros(n_candidates, dtype=float)
                if support.any():
                    x[support] = np.maximum(block, 0.0)

                # Dual feasibility off the support: a negative gradient entry means
                # admitting that candidate would lower the objective.
                gradient = gram @ x - linear
                candidates = (~support) & (gradient < 0.0)
                if not candidates.any():
                    break
                support[int(np.argmin(np.where(candidates, gradient, 0.0)))] = True
            estimates[index] = x

    violation = lasso_kkt_violation(A_S, Y, estimates, alpha)
    if diagnostics is not None:
        diagnostics["n_warm_start_failures"] = int(warm_start_failures)
    return estimates, int(np.count_nonzero(violation > KKT_TOLERANCE))


def _score_oracle_ml(A_S: np.ndarray, Y: np.ndarray, magnitudes: np.ndarray) -> np.ndarray:
    """Known-magnitude matched filter: a linear-model reference, **not** a ceiling.

    Under additive Gaussian noise, a uniform prior over candidates, and the
    assumption that the observation really is ``q a_j + noise``, the Bayes-optimal
    single-leak rule with a *known* magnitude ``q`` is ``argmin_j ||y - q a_j||^2``.
    It consumes the true magnitude, so it can never be reported as deployable
    performance.

    It is tempting to call this an upper bound on achievable accuracy. It is not,
    and this repository's own data says so: the amplitude-optimised nearest-
    signature rule beats it. The reason is that observations here come from a
    nonlinear hydraulic solve, and on half the locked-test states from perturbed
    truth parameters, so ``y`` is not ``q a_j + noise``. Fixing the amplitude at the
    true ``q`` makes the filter absorb the full linearisation and mismatch error,
    while a rule that profiles the amplitude out simply rescales past it. Its
    accuracy consequently *falls* as the leak grows and collapses under model
    mismatch -- the opposite of every deployable estimator.

    That failure is the point of keeping it: the gap between this filter and the
    amplitude-free rule measures how far the real forward model departs from the
    linearisation the inverse methods are built on.

    Scores are returned as ``max_k r_k - r_j`` so the contract's non-negativity
    holds and the ranking is preserved; the absolute values are not magnitude
    estimates and the mass-based set rules do not apply.
    """
    magnitudes = np.asarray(magnitudes, dtype=float).reshape(-1, 1)
    predicted = magnitudes[:, :, None] * A_S[None, :, :]
    residual = Y[:, :, None] - predicted
    squared = np.sum(residual**2, axis=1)
    return np.max(squared, axis=1, keepdims=True) - squared


def score_vectors_with_diagnostics(
    method: str,
    A_S: np.ndarray,
    Y: np.ndarray,
    config: ScoreConfig,
    magnitudes: np.ndarray | None = None,
) -> tuple[np.ndarray, dict]:
    """Return ``(scores, diagnostics)`` for one estimator over an observation block.

    ``scores`` has shape ``(n_rows, n_candidates)``, is finite, and is
    non-negative for every method, satisfying the contract this module is built
    around.

    The diagnostics dictionary separates two things the v1 return signature ran
    together under the single name ``n_fallback``: a solver *fallback*, meaning the
    primary numerical route raised and a documented alternative answered instead,
    and a solver *non-convergence*, meaning the route returned but did not reach
    the optimum. NNLS produces the first and LASSO the second; reporting them under
    one label made the run report's "fallback rate" wrong for two of its rows.
    """
    if config.solver_variant not in SOLVER_VARIANTS:
        raise ValueError(f"unknown solver_variant: {config.solver_variant}")

    A_S = np.asarray(A_S, dtype=float)
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    repaired = config.solver_variant == "repaired"

    # Only the coefficient-based estimators see the scaling mode. Nearest-signature
    # divides by column energy and is already scale-free; the matched filter is
    # defined on physical magnitude. Rescaling either would change what they are.
    A_fit, norms = scale_columns(A_S, config.column_scaling)

    diagnostics: dict = {
        "method": method,
        "solver_variant": config.solver_variant,
        "n_rows": int(Y.shape[0]),
        "n_fallback": 0,
        "n_unconverged": 0,
        "n_warm_start_failures": 0,
        "max_kkt_violation": float("nan"),
        "median_kkt_violation": float("nan"),
        "solver": None,
    }

    if method == "nnls_bvls":
        if repaired:
            scores, n_fallback = _score_nnls_bvls_exact(A_fit, Y)
            diagnostics["solver"] = "scipy.optimize.lsq_linear(method='bvls', bounds=(0, inf))"
        else:
            from research_pipeline.pilot_evaluation import localise_nnls

            scores, n_fallback = localise_nnls(A_fit, Y)
            diagnostics["solver"] = "scipy.optimize.nnls -> lsq_linear(bvls) on failure"
        diagnostics["n_fallback"] = int(n_fallback)
        scores = scores / norms[None, :]
    elif method == "nearest_signature":
        from research_pipeline.pilot_evaluation import localise_nearest_signature

        scores, n_fallback = localise_nearest_signature(A_S, Y, config.noise_sd), 0
        diagnostics["solver"] = "closed-form amplitude-optimised matched filter"
    elif method == "ridge":
        scores, n_fallback = _score_ridge(A_fit, Y, config.ridge_alpha_relative) / norms[None, :], 0
        diagnostics["solver"] = "closed-form Tikhonov solve"
    elif method == "lasso":
        if repaired:
            coefficients, n_unconverged = _score_lasso_repaired(
                A_fit, Y, config, diagnostics=diagnostics
            )
            diagnostics["solver"] = "LassoLars warm start + Lawson-Hanson active set on the penalised normal equations"
        else:
            coefficients, n_unconverged = _score_lasso(A_fit, Y, config)
            diagnostics["solver"] = f"sklearn.linear_model.Lasso (coordinate descent, max_iter={config.lasso_max_iter})"
        violation = lasso_kkt_violation(A_fit, Y, coefficients, config.lasso_alpha)
        diagnostics["n_unconverged"] = int(np.count_nonzero(violation > KKT_TOLERANCE))
        diagnostics["max_kkt_violation"] = float(np.max(violation))
        diagnostics["median_kkt_violation"] = float(np.median(violation))
        # v1 reported the coordinate-descent warning count through the fallback
        # channel. Preserved verbatim so this function stays a drop-in for the
        # shipped runner, and disambiguated in the diagnostics above.
        n_fallback = int(n_unconverged)
        diagnostics["n_solver_reported_unconverged"] = int(n_unconverged)
        scores = coefficients / norms[None, :]
    elif method == "oracle_ml":
        if magnitudes is None:
            raise ValueError("oracle_ml requires the true magnitudes; it is an oracle by construction")
        scores, n_fallback = _score_oracle_ml(A_S, Y, magnitudes), 0
        diagnostics["solver"] = "known-magnitude matched filter (oracle)"
    else:
        raise ValueError(f"unknown method: {method}")

    scores = np.asarray(scores, dtype=float)
    if scores.shape != (Y.shape[0], A_S.shape[1]):
        raise ValueError(f"{method} returned shape {scores.shape}, expected {(Y.shape[0], A_S.shape[1])}")
    if not np.all(np.isfinite(scores)):
        raise ValueError(f"{method} returned non-finite scores")
    if np.any(scores < 0.0):
        raise ValueError(f"{method} violated the non-negative score contract")
    diagnostics["n_fallback_or_unconverged"] = int(n_fallback)
    return scores, diagnostics


def score_vectors(
    method: str,
    A_S: np.ndarray,
    Y: np.ndarray,
    config: ScoreConfig,
    magnitudes: np.ndarray | None = None,
) -> tuple[np.ndarray, int]:
    """Return ``(scores, n_fallback)`` for one estimator over an observation block.

    Thin compatibility wrapper over :func:`score_vectors_with_diagnostics`, kept so
    the v1 runner and every existing caller keep the exact signature and the exact
    numbers they had. New callers should prefer the diagnostics form, which does
    not conflate a fallback with a non-convergence.
    """
    scores, diagnostics = score_vectors_with_diagnostics(method, A_S, Y, config, magnitudes=magnitudes)
    return scores, int(diagnostics["n_fallback_or_unconverged"])


def ranked_order_with_tiebreak(
    scores: np.ndarray,
    rng: np.random.Generator,
    near_tie_rtol: float = 1e-9,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Descending rank order with uniformly random tie-breaking.

    Returns ``(order, exact_ties_at_top, near_ties_at_top)``. A random permutation
    is applied before a *stable* descending sort, which makes every ordering of a
    tied block equally likely; using ``np.argsort`` directly would return the
    lowest column index and bias results toward low-numbered nodes.
    """
    scores = np.atleast_2d(np.asarray(scores, dtype=float))
    permutation = np.argsort(rng.random(scores.shape), axis=1)
    permuted = np.take_along_axis(scores, permutation, axis=1)
    ranking = np.argsort(-permuted, axis=1, kind="stable")
    order = np.take_along_axis(permutation, ranking, axis=1)

    top = np.max(scores, axis=1, keepdims=True)
    exact = np.count_nonzero(scores == top, axis=1)
    near = np.count_nonzero(scores >= top * (1.0 - float(near_tie_rtol)), axis=1)
    return order, exact.astype(int), near.astype(int)


def true_node_rank(order: np.ndarray, truth_column: np.ndarray) -> np.ndarray:
    """One-based rank of the true candidate in each row's descending order."""
    order = np.atleast_2d(np.asarray(order, dtype=int))
    truth_column = np.asarray(truth_column, dtype=int)
    positions = np.argmax(order == truth_column[:, None], axis=1)
    return positions.astype(int) + 1


def distance_tolerant_rank(order: np.ndarray, truth_column: np.ndarray, hop: np.ndarray, tolerance: int) -> np.ndarray:
    """One-based rank of the first candidate within ``tolerance`` hops of the truth.

    Ranking the true node seventh while its immediate neighbour ranks first is not
    a field failure. This is the rank a crew would actually experience when they
    are willing to walk ``tolerance`` pipes from the node they were sent to.
    """
    order = np.atleast_2d(np.asarray(order, dtype=int))
    truth_column = np.asarray(truth_column, dtype=int)
    acceptable = hop[truth_column, :] <= float(tolerance)
    hit = np.take_along_axis(acceptable, order, axis=1)
    return (np.argmax(hit, axis=1) + 1).astype(int)


# --- set construction rules --------------------------------------------------


def fixed_size_sets(order: np.ndarray, k: int) -> np.ndarray:
    """Boolean membership mask for the top-``k`` rule."""
    order = np.atleast_2d(np.asarray(order, dtype=int))
    mask = np.zeros(order.shape, dtype=bool)
    np.put_along_axis(mask, order[:, : int(k)], True, axis=1)
    return mask


def relative_threshold_sets(scores: np.ndarray, tau: float) -> np.ndarray:
    """Boolean membership mask for ``S = { j : s_j >= tau * max(s) }``.

    The set grows when the estimator is unsure. A row whose scores are all zero
    (an abstaining LASSO solve, for example) admits every candidate, which is the
    honest reading: that estimate contains no localising information at all.
    """
    scores = np.atleast_2d(np.asarray(scores, dtype=float))
    top = np.max(scores, axis=1, keepdims=True)
    degenerate = top <= 0.0
    mask = scores >= float(tau) * top
    return np.where(degenerate, True, mask)


def cumulative_mass_sets(scores: np.ndarray, order: np.ndarray, proportion: float) -> np.ndarray:
    """Smallest descending-score prefix whose mass reaches ``proportion`` of the total.

    Only meaningful for methods whose scores are magnitude-like; a fit statistic
    has no total mass to take a proportion of.
    """
    scores = np.atleast_2d(np.asarray(scores, dtype=float))
    order = np.atleast_2d(np.asarray(order, dtype=int))
    ordered = np.take_along_axis(scores, order, axis=1)
    totals = ordered.sum(axis=1, keepdims=True)
    safe = np.where(totals > 0.0, totals, 1.0)
    cumulative = np.cumsum(ordered, axis=1) / safe
    counts = np.argmax(cumulative >= float(proportion), axis=1) + 1
    counts = np.where(totals.ravel() > 0.0, counts, scores.shape[1])
    mask = np.zeros(scores.shape, dtype=bool)
    for row, count in enumerate(counts):
        mask[row, order[row, : int(count)]] = True
    return mask


# --- set geometry ------------------------------------------------------------


@dataclass(frozen=True)
class NetworkGeometry:
    """Precomputed graph quantities every set metric needs."""

    node_ids: list[int]
    candidate_positions: np.ndarray
    hop_all: np.ndarray
    length_all: np.ndarray
    edge_ends: np.ndarray
    edge_lengths: np.ndarray

    @property
    def hop(self) -> np.ndarray:
        """Hop distances restricted to the candidate set."""
        return self.hop_all[np.ix_(self.candidate_positions, self.candidate_positions)]

    @property
    def length(self) -> np.ndarray:
        """Pipe-length distances restricted to the candidate set."""
        return self.length_all[np.ix_(self.candidate_positions, self.candidate_positions)]


def set_geometry_metrics(mask: np.ndarray, geometry: NetworkGeometry) -> dict[str, np.ndarray]:
    """Size, diameter, component count, and survey burden for each candidate set.

    ``survey_length_m`` is the total length of pipe with at least one endpoint in
    the set. The plan's original definition -- the length of the *induced*
    subgraph -- costs a scattered set at zero metres, which inverts the intended
    ordering; counting incident pipe charges every isolated candidate for the
    pipes a crew would actually have to walk to inspect it.
    """
    mask = np.atleast_2d(np.asarray(mask, dtype=bool))
    n_rows, n_candidates = mask.shape
    positions = geometry.candidate_positions
    hop = geometry.hop

    sizes = mask.sum(axis=1).astype(float)
    diameters = np.zeros(n_rows, dtype=float)
    components = np.zeros(n_rows, dtype=float)
    survey = np.zeros(n_rows, dtype=float)

    node_count = geometry.hop_all.shape[0]
    ends = geometry.edge_ends
    edge_lengths = geometry.edge_lengths

    for row in range(n_rows):
        members = np.flatnonzero(mask[row])
        if members.size == 0:
            continue
        block = hop[np.ix_(members, members)]
        diameters[row] = float(np.max(block))

        member_nodes = positions[members]
        in_set = np.zeros(node_count, dtype=bool)
        in_set[member_nodes] = True

        internal = in_set[ends[:, 0]] & in_set[ends[:, 1]]
        adjacency = np.zeros((members.size, members.size), dtype=bool)
        if internal.any():
            lookup = {int(node): index for index, node in enumerate(member_nodes)}
            for source, target in ends[internal]:
                i, j = lookup[int(source)], lookup[int(target)]
                adjacency[i, j] = adjacency[j, i] = True
        np.fill_diagonal(adjacency, True)
        components[row] = float(connected_components(adjacency, directed=False)[0])

        incident = in_set[ends[:, 0]] | in_set[ends[:, 1]]
        survey[row] = float(edge_lengths[incident].sum())

    return {
        "set_size": sizes,
        "set_diameter_hop": diameters,
        "set_components": components,
        "survey_length_m": survey,
    }


def miss_distance(mask: np.ndarray, truth_column: np.ndarray, distances: np.ndarray) -> np.ndarray:
    """``min_{n in S} d(n, n*)``; zero when the set covers the truth.

    Graded credit for near-misses. A set that stops one pipe short of the leak is
    not the same failure as one that points across the network, and a bare
    coverage rate cannot tell them apart.
    """
    mask = np.atleast_2d(np.asarray(mask, dtype=bool))
    truth_column = np.asarray(truth_column, dtype=int)
    rows = np.arange(mask.shape[0])
    truth_distances = distances[truth_column, :]
    masked = np.where(mask, truth_distances, np.inf)
    values = np.min(masked, axis=1)
    covered = mask[rows, truth_column]
    return np.where(covered, 0.0, values)


def jaccard_with_reference(mask: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Jaccard overlap between each candidate set and its reference ambiguity set."""
    mask = np.atleast_2d(np.asarray(mask, dtype=bool))
    reference = np.atleast_2d(np.asarray(reference, dtype=bool))
    intersection = np.count_nonzero(mask & reference, axis=1).astype(float)
    union = np.count_nonzero(mask | reference, axis=1).astype(float)
    return np.where(union > 0.0, intersection / np.where(union > 0.0, union, 1.0), np.nan)


# --- metric layer ------------------------------------------------------------


def point_metrics(frame: pd.DataFrame, d_cat: int) -> dict[str, float]:
    """Point-estimate summary for one slice of the trial table.

    Median and p90 are reported alongside the mean because the error distribution
    is bimodal -- right family or wrong family -- and a mean of three hops
    describes no actual scenario.
    """
    if frame.empty:
        return {}
    hop = frame["point_error_hop"].to_numpy(dtype=float)
    length = frame["point_error_len_m"].to_numpy(dtype=float)
    return {
        "n_trials": int(len(frame)),
        "exact_accuracy": float(np.mean(hop == 0.0)),
        "within_1_hop": float(np.mean(hop <= 1.0)),
        "within_2_hop": float(np.mean(hop <= 2.0)),
        "within_3_hop": float(np.mean(hop <= 3.0)),
        "mean_hop_error": float(np.mean(hop)),
        "median_hop_error": float(np.median(hop)),
        "p90_hop_error": float(np.percentile(hop, 90.0)),
        "median_len_error_m": float(np.median(length)),
        "p90_len_error_m": float(np.percentile(length, 90.0)),
        "catastrophic_rate": float(np.mean(hop > float(d_cat))),
        "mean_tie_multiplicity": float(np.mean(frame["tie_multiplicity_exact"].to_numpy(dtype=float))),
        "abstention_rate": float(np.mean(frame["abstained"].to_numpy(dtype=float))),
    }


def rank_metrics(frame: pd.DataFrame) -> dict[str, float]:
    """Ranked-estimate summary, including the distance-tolerant ranks."""
    if frame.empty:
        return {}
    rank = frame["true_rank"].to_numpy(dtype=float)
    summary = {
        "n_trials": int(len(frame)),
        "mrr": float(np.mean(1.0 / rank)),
        "median_true_rank": float(np.median(rank)),
        "p90_true_rank": float(np.percentile(rank, 90.0)),
    }
    for tolerance in (0, 1, 2):
        column = f"tolerant_rank_d{tolerance}"
        if column in frame.columns:
            values = frame[column].to_numpy(dtype=float)
            summary[f"mrr_d{tolerance}"] = float(np.mean(1.0 / values))
            summary[f"median_rank_d{tolerance}"] = float(np.median(values))
    return summary


def cmc_curve(frame: pd.DataFrame, column: str, max_k: int) -> pd.DataFrame:
    """Cumulative match characteristic: fraction matched by rank ``k``, swept over ``k``."""
    values = frame[column].to_numpy(dtype=float)
    ks = np.arange(1, int(max_k) + 1)
    return pd.DataFrame({"k": ks, "match_rate": [float(np.mean(values <= k)) for k in ks]})


def error_decomposition(frame: pd.DataFrame, prefix: str) -> dict[str, float]:
    """Exact / confusable / genuine-failure shares under one ambiguity construction.

    ``prefix`` selects the construction (``sep`` for the separability ceiling,
    ``clique`` or ``single`` for the cosine ones). The three buckets are mutually
    exclusive and exhaust the trials, so the ceiling is ``exact + confusable``.
    """
    if frame.empty:
        return {}
    exact = frame["point_error_hop"].to_numpy(dtype=float) == 0.0
    same = frame[f"{prefix}_same_group"].to_numpy(dtype=bool)
    confusable = same & ~exact
    failure = ~same & ~exact
    return {
        "n_trials": int(len(frame)),
        "exact": float(np.mean(exact)),
        "right_group_wrong_member": float(np.mean(confusable)),
        "wrong_group": float(np.mean(failure)),
        "collapsed_accuracy": float(np.mean(exact | same)),
        "mean_group_size": float(np.mean(frame[f"{prefix}_group_size"].to_numpy(dtype=float))),
    }
