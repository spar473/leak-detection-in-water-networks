"""Phase 2B: correctness gates for the linear estimators of the point study.

Phase 2A established *what location information the sensor configuration
contains* and, in the process, found that the production Jacobian's root-finder
tolerance manufactured separability the physics does not support. This module
answers the next question, and keeps two halves of it strictly apart:

``solver correctness``
    Does the implementation return a point that satisfies the optimality
    conditions of the objective it claims to solve? This is a question about
    code and numerics. It is answered by residuals, feasibility violations and
    KKT residuals, never by accuracy.

``estimator recovery``
    Given a point that *is* optimal, does that optimum identify the true leak
    node? This is a question about the objective, the sensor layout, and the
    geometry of the candidate columns. It is answered by accuracy, rank and
    support statistics, never by convergence flags.

The distinction is not pedantic here. On exact, matched, noise-free linear data
(``LL0``) every non-negative least-squares route reaches an objective value of
zero to machine precision -- the global minimum, unimprovable -- and still
reports the wrong node most of the time. A study that measured only accuracy
would call that a solver defect; a study that measured only convergence would
call it a success. It is neither. :func:`optimal_face` is the routine that
settles it, by enumerating the *set* of coefficient vectors that attain the same
global minimum.

Nothing in this module rebuilds, retunes, or rescales anything that Phase 1
froze. The Jacobian construction (forward difference, ``epsilon = 1e-5``,
``root_tolerance = 1e-14``) is taken as given, parameter mismatch is disabled by
construction because no ``TruthParameters`` object is ever built, and the frozen
benchmark hyperparameters are recorded as constants so a diagnostic path can be
marked against them rather than replace them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import pandas as pd

# --- frozen configuration -----------------------------------------------------

#: Jacobian construction validated in Phase 2A. Not a tunable of this phase.
VALIDATED_ROOT_TOLERANCE: float = 1e-14
#: Production root-finder tolerance, retained as a legacy-comparability arm only.
LEGACY_ROOT_TOLERANCE: float = 1e-9
PRODUCTION_EPSILON: float = 1e-5
PRODUCTION_SCHEME: str = "forward"
PRODUCTION_SOLVER_TOLERANCE: float = 1e-3

#: Locked measurement noise of the point-versus-set study.
SENSOR_NOISE_SD: float = 1e-4

#: Tie-break seed of the frozen benchmark, reused so the tie contract is the same
#: object under test rather than a new one.
TIEBREAK_SEED: int = 20260815

#: Hyperparameters selected on the design partition of the frozen benchmark and
#: locked there. Recorded so an alpha- or lambda-path can be *marked* against the
#: benchmark without any possibility of silently replacing it.
FROZEN_RIDGE_ALPHA_RELATIVE: dict[str, float] = {"raw": 1e-4, "unit": 1e-6}
FROZEN_LASSO_ALPHA: dict[str, float] = {"raw": 1e-9, "unit": 1e-6}

#: Relative threshold above which a coefficient counts as "in the support".
SUPPORT_RELATIVE_TOLERANCE: float = 1e-9

#: Relative KKT residual above which a solve is declared non-optimal. Matches the
#: tolerance the shipped LASSO audit already uses, so the two are commensurable.
KKT_TOLERANCE: float = 1e-6

#: Singular values below this fraction of the largest are treated as zero when a
#: rank is needed. Chosen from Phase 2A's measurements, not from convenience: the
#: numerical reproducibility floor plateaus at ``3.5e-10`` relative and the
#: within-structural-class column gap of the validated Jacobian sits at
#: ``1.5e-13`` relative, so anything under ``1e-9`` is dust by construction.
#: NumPy's default cut-off is ``~1e-14`` here, which is *below* the dust level and
#: would report two bitwise-near-identical twin columns as rank 2.
RANK_RELATIVE_TOLERANCE: float = 1e-9

#: Relative gap below which two scores are treated as tied when comparing two
#: rankings. Ranking equivalence between two formulas for the same quantity can
#: only ever hold up to ties; requiring bitwise-identical orderings would fail on
#: exactly-degenerate candidates for reasons that have nothing to do with the
#: claim under test.
RANK_TIE_RELATIVE_TOLERANCE: float = 1e-9


# --- context ------------------------------------------------------------------


@dataclass
class ValidationContext:
    """Everything Phase 2B reads, built once and shared by every gate.

    ``A`` is the full ``(n_sensors, n_nodes)`` Jacobian; ``A_S`` is the candidate
    block actually inverted. Both are carried because the structural argument is
    stated over node ids and the linear algebra over candidate positions, and
    conflating the two indexings is the single easiest way to produce a wrong
    answer that looks right.
    """

    dataset: str
    network: object
    sensors: list[int]
    graph: nx.Graph
    candidates: list[int]
    A: np.ndarray
    root_tolerance: float
    total_demand: float
    classes: list[list[int]] = field(init=False)
    fold: dict[int, int] = field(init=False)
    ceiling: float = field(init=False)
    hop: np.ndarray = field(init=False)
    position: dict[int, int] = field(init=False)

    def __post_init__(self) -> None:
        from research_pipeline import model_validation as mv

        representative = mv.structural_equivalence_classes(self.graph, self.sensors, source_node=0)
        self.classes = mv.classes_from_representatives(representative, self.candidates)
        self.fold = mv.representative_lookup(self.classes)
        self.ceiling = mv.structural_ceiling(self.classes)
        self.position = {int(node): index for index, node in enumerate(self.candidates)}
        self.hop = hop_distance_matrix(self.graph, self.candidates)

    @property
    def A_S(self) -> np.ndarray:
        return self.A[:, self.candidates]

    @property
    def n_candidates(self) -> int:
        return len(self.candidates)

    @property
    def n_sensors(self) -> int:
        return len(self.sensors)


def hop_distance_matrix(graph: nx.Graph, nodes: list[int]) -> np.ndarray:
    """All-pairs hop distance restricted to ``nodes``, in candidate order."""
    lengths = dict(nx.all_pairs_shortest_path_length(graph))
    size = len(nodes)
    matrix = np.full((size, size), np.inf, dtype=float)
    for row, source in enumerate(nodes):
        reachable = lengths.get(int(source), {})
        for column, target in enumerate(nodes):
            if int(target) in reachable:
                matrix[row, column] = float(reachable[int(target)])
    return matrix


def load_context(
    root: object,
    dataset: str,
    root_tolerance: float = VALIDATED_ROOT_TOLERANCE,
) -> ValidationContext:
    """Load the network and build the Jacobian at ``root_tolerance``.

    The construction is Phase 2A's, unchanged: forward difference at
    ``epsilon = 1e-5``, warm-started from the shared zero-leak baseline. Only the
    root-finder tolerance is a parameter, because that is the one Phase 2A
    changed and the one whose effect has to remain measurable.
    """
    from pathlib import Path

    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    from research_pipeline import model_validation as mv

    dataset_dir = Path(root) / "data" / "current" / dataset
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"dataset not found: {dataset_dir}")
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    graph = nx.Graph()
    graph.add_nodes_from(int(node) for node in network.nodes)
    graph.add_edges_from((int(a), int(b)) for a, b in network.edges)
    candidates = [index for index in range(network.num_nodes) if index != 0]

    solver = HydraulicSolver(
        network,
        tolerance=PRODUCTION_SOLVER_TOLERANCE,
        relax=0.4,
        root_tolerance=float(root_tolerance),
    )
    probe = mv.HydraulicProbe(solver=solver, demands=network.demands, sensor_nodes=sensors)
    A = mv.build_jacobian(probe, PRODUCTION_EPSILON, scheme=PRODUCTION_SCHEME)

    return ValidationContext(
        dataset=dataset,
        network=network,
        sensors=sensors,
        graph=graph,
        candidates=candidates,
        A=A,
        root_tolerance=float(root_tolerance),
        total_demand=float(np.sum(np.asarray(network.demands)[1:])),
    )


# --- candidate taxonomy -------------------------------------------------------


def candidate_taxonomy(
    context: ValidationContext,
    hydraulic_residual: np.ndarray,
    observed_norm: np.ndarray,
    noise_sd: float = SENSOR_NOISE_SD,
) -> pd.DataFrame:
    """Classify every candidate into the three Phase 2A identifiability tiers.

    ``hydraulic_residual[i, j]`` is Phase 2A's nonlinear cross-fit residual --
    ``min_q ||y_i - f_NL(q e_j)|| / ||y_i||`` -- computed with no Jacobian
    anywhere, and ``observed_norm[i]`` is ``||y_i||`` at the same magnitude. The
    tiers are, in strict precedence order:

    ``structural_equivalent``
        In a topological equivalence class of size > 1. Irreducible: no
        estimator, sensor budget or noise level separates these.
    ``noise_equivalent``
        Structurally a singleton, but some other candidate reproduces its
        observation to within one noise realisation. Separable in exact
        arithmetic; not separable at this sigma. Moves if sigma improves.
    ``separable``
        Neither. The only tier where an exact-node miss is chargeable to the
        estimator.

    The noise tier is deliberately *not* defined from a column-cosine threshold.
    Cosine is a property of ``A``, and Phase 2A showed how ``A`` was built can
    invent separability; the cross-fit is a property of the physics.
    """
    threshold = float(noise_sd) * np.sqrt(context.n_sensors)
    absolute = np.asarray(hydraulic_residual, dtype=float) * np.asarray(observed_norm, dtype=float)[:, None]
    np.fill_diagonal(absolute, np.inf)

    # Directional by row, deliberately. The question a candidate's own
    # recoverability turns on is "can some *other* candidate reproduce the
    # observation this one generates?", which is row ``i`` of the cross-fit. The
    # symmetric OR is wrong here and not merely conservative: a candidate whose
    # own signal sits under the detection floor is explained by everything, and
    # ORing would propagate that candidate's non-detectability onto every strong
    # candidate it happens to resemble from the other side.
    indistinguishable = absolute <= threshold

    A_S = context.A_S
    norms = np.linalg.norm(A_S, axis=0)
    unit = A_S / np.where(norms > 0.0, norms, 1.0)
    cosines = np.clip(unit.T @ unit, -1.0, 1.0)

    class_of = {int(node): index for index, group in enumerate(context.classes) for node in group}
    size_of = {int(node): len(group) for group in context.classes for node in group}

    rows: list[dict] = []
    for index, node in enumerate(context.candidates):
        structural = size_of[int(node)] > 1
        partners = [
            int(context.candidates[k])
            for k in np.flatnonzero(indistinguishable[index])
            if context.fold[int(context.candidates[k])] != context.fold[int(node)]
        ]
        noise_equivalent = bool(partners) and not structural
        if structural:
            tier = "structural_equivalent"
        elif noise_equivalent:
            tier = "noise_equivalent"
        else:
            tier = "separable"

        # Coherence measured *outside* the structural class, so an exactly
        # duplicated column does not masquerade as a near-collinearity finding.
        outside = np.array(
            [
                context.fold[int(other)] != context.fold[int(node)]
                for other in context.candidates
            ],
            dtype=bool,
        )
        coherence = float(np.max(np.abs(cosines[index][outside]))) if outside.any() else np.nan
        nearest = int(context.candidates[int(np.flatnonzero(outside)[int(np.argmax(np.abs(cosines[index][outside])))])])

        rows.append(
            {
                "candidate_index": index,
                "node": int(node),
                "structural_class_id": class_of[int(node)],
                "structural_class_size": size_of[int(node)],
                "structural_class_members": ",".join(
                    str(n) for n in context.classes[class_of[int(node)]]
                ),
                "is_structural_singleton": not structural,
                "is_noise_equivalent": noise_equivalent,
                "noise_equivalent_partners": ",".join(str(n) for n in partners),
                "n_noise_equivalent_partners": len(partners),
                "identifiability_tier": tier,
                "column_norm": float(norms[index]),
                "max_coherence_outside_class": coherence,
                "most_coherent_node_outside_class": nearest,
                "min_cross_fit_residual_outside_class_m": float(
                    np.min(absolute[index][outside]) if outside.any() else np.nan
                ),
                "noise_equivalence_threshold_m": threshold,
            }
        )
    return pd.DataFrame(rows)


# --- non-negative least squares: solvers and their optimality conditions -------


def solve_nnls(A: np.ndarray, y: np.ndarray, maxiter: int | None = None) -> dict:
    """``scipy.optimize.nnls`` with its failure branch captured rather than raised.

    The shipped ``v1`` route wraps this call in a try/except that silently falls
    back to BVLS. Here the exception is recorded as a *status*, because whether
    the primary route converged is one of the facts under test.
    """
    from scipy.optimize import nnls

    cap = int(maxiter) if maxiter is not None else max(1000, 20 * A.shape[1])
    try:
        x, rnorm = nnls(A, y, maxiter=cap)
        return {"x": np.asarray(x, dtype=float), "status": "converged", "message": "", "rnorm": float(rnorm)}
    except (RuntimeError, np.linalg.LinAlgError) as error:
        return {
            "x": np.zeros(A.shape[1], dtype=float),
            "status": type(error).__name__,
            "message": str(error),
            "rnorm": float("nan"),
        }


def solve_bvls(A: np.ndarray, y: np.ndarray) -> dict:
    """``lsq_linear(method='bvls')`` on the identical ``[0, inf)`` box.

    Same objective, same feasible set, different algorithm -- which is what makes
    the NNLS/BVLS comparison a controlled one. BVLS starts from the unconstrained
    minimum-norm least-squares solution and walks an active set from there; that
    starting point is worth remembering when a disagreement turns out to be a
    choice between two exactly-optimal vertices.
    """
    from scipy.optimize import lsq_linear

    result = lsq_linear(A, y, bounds=(0.0, np.inf), method="bvls")
    return {
        "x": np.asarray(result.x, dtype=float),
        "status": "converged" if result.success else f"status_{int(result.status)}",
        "message": str(result.message),
        "n_iterations": int(result.nit),
        "optimality": float(result.optimality),
    }


def nnls_optimality(A: np.ndarray, y: np.ndarray, x: np.ndarray) -> dict:
    """Feasibility, stationarity and complementarity of a claimed NNLS optimum.

    For ``min_x ||A x - y||^2`` subject to ``x >= 0`` the KKT system is

        x >= 0,     g = A^T (A x - y) >= 0,     x_j g_j = 0 for every j.

    All three are reported separately and in *relative* units, because the
    gradient scale differs by four orders of magnitude between the raw and
    unit-norm column parameterisations and an absolute residual would not be
    comparable across them.
    """
    A = np.asarray(A, dtype=float)
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)

    residual = A @ x - y
    gradient = A.T @ residual
    gradient_scale = float(np.max(np.abs(A.T @ y)))
    gradient_scale = gradient_scale if gradient_scale > 0.0 else 1.0
    coefficient_scale = float(np.max(np.abs(x)))
    coefficient_scale = coefficient_scale if coefficient_scale > 0.0 else 1.0

    feasibility = float(max(0.0, -np.min(x))) if x.size else 0.0
    dual = float(max(0.0, -np.min(gradient) / gradient_scale))
    complementarity = float(np.max(np.abs(x * gradient)) / (coefficient_scale * gradient_scale))

    observation_norm = float(np.linalg.norm(y))
    return {
        "objective": 0.5 * float(residual @ residual),
        "residual_norm": float(np.linalg.norm(residual)),
        "relative_residual": float(np.linalg.norm(residual) / observation_norm)
        if observation_norm > 0.0
        else np.nan,
        "feasibility_violation": feasibility,
        "feasibility_violation_relative": feasibility / coefficient_scale,
        "dual_violation": dual,
        "complementarity_violation": complementarity,
        "kkt_violation": float(max(dual, complementarity)),
    }


def support_of(x: np.ndarray, relative_tolerance: float = SUPPORT_RELATIVE_TOLERANCE) -> np.ndarray:
    """Indices carrying material mass, relative to the largest coefficient.

    An absolute cut-off is not usable here: coefficients are physical leak rates
    of order ``1e-5`` in the raw parameterisation and of order ``1e-2`` in the
    unit-norm one, so a fixed threshold would report a different support for the
    same solution depending on how the columns were scaled.
    """
    x = np.asarray(x, dtype=float)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    if peak <= 0.0:
        return np.zeros(0, dtype=int)
    return np.flatnonzero(np.abs(x) > float(relative_tolerance) * peak)


def concentration(x: np.ndarray) -> dict:
    """How much of the recovered mass sits on how few candidates."""
    x = np.asarray(x, dtype=float)
    total = float(np.sum(np.abs(x)))
    if total <= 0.0:
        return {"top1_mass_fraction": np.nan, "top3_mass_fraction": np.nan, "participation_ratio": np.nan}
    share = np.sort(np.abs(x) / total)[::-1]
    return {
        "top1_mass_fraction": float(share[0]),
        "top3_mass_fraction": float(np.sum(share[:3])),
        # Inverse participation ratio: the effective number of active candidates.
        "participation_ratio": float(1.0 / np.sum(share**2)),
    }


# --- the optimal face ---------------------------------------------------------


def optimal_face(
    A: np.ndarray,
    y: np.ndarray,
    residual_tolerance: float = 0.0,
    true_index: int | None = None,
) -> dict:
    """Enumerate the set of coefficient vectors attaining the global optimum.

    On ``LL0`` the observation is generated as ``y = q a_j`` from the very matrix
    being inverted, so ``x = q e_j`` is feasible and drives the residual to zero.
    Zero is the infimum of a sum of squares, so *every* minimiser has zero
    residual and the optimal set is exactly

        F = { x >= 0 : A x = y },

    an intersection of a 32-dimensional affine subspace with the non-negative
    orthant. Whether NNLS "found the leak" is therefore not a question about the
    solver at all -- it is the question of whether ``F`` is a single point.

    For each candidate this solves two linear programs, ``max x_j`` and (for the
    true node) ``min x_j``, over ``F``. A candidate whose maximum is positive can
    carry mass in *some* exactly-optimal solution; the collection of those is the
    admissible support ``S*``, and ``dim F = |S*| - rank(A[:, S*])``.

    The system is normalised by ``||y||_inf`` before it reaches the LP, so the
    solver's absolute feasibility tolerance acts as a relative one on a problem
    whose natural scale is 1. ``residual_tolerance`` relaxes the equality to a
    box of that relative half-width; the default of 0 asks the exact question and
    the ladder in the runner shows the answer is not tolerance-sensitive.
    """
    from scipy.optimize import linprog

    A = np.asarray(A, dtype=float)
    y = np.asarray(y, dtype=float)
    n = A.shape[1]
    scale = float(np.max(np.abs(y)))
    if scale <= 0.0:
        raise ValueError("optimal_face requires a non-zero observation")
    A_n, y_n = A / scale, y / scale

    delta = float(residual_tolerance)
    if delta > 0.0:
        kwargs = {
            "A_ub": np.vstack([A_n, -A_n]),
            "b_ub": np.concatenate([y_n + delta, -y_n + delta]),
        }
    else:
        kwargs = {"A_eq": A_n, "b_eq": y_n}

    maximum = np.full(n, np.nan, dtype=float)
    minimum = np.full(n, np.nan, dtype=float)
    failures = 0
    for j in range(n):
        objective = np.zeros(n, dtype=float)
        objective[j] = -1.0
        upper = linprog(objective, bounds=(0.0, None), method="highs", **kwargs)
        if upper.success:
            maximum[j] = float(-upper.fun)
        else:
            failures += 1

    if true_index is not None:
        objective = np.zeros(n, dtype=float)
        objective[int(true_index)] = 1.0
        lower = linprog(objective, bounds=(0.0, None), method="highs", **kwargs)
        if lower.success:
            minimum[int(true_index)] = float(lower.fun)

    positive = np.max(np.abs(maximum[np.isfinite(maximum)]), initial=0.0)
    admissible = np.flatnonzero(np.nan_to_num(maximum) > 1e-9 * positive) if positive > 0.0 else np.zeros(0, dtype=int)
    if admissible.size:
        block = A[:, admissible]
        singular = np.linalg.svd(block, compute_uv=False)
        rank = int(np.sum(singular > RANK_RELATIVE_TOLERANCE * float(singular[0])))
        rank_machine = int(np.linalg.matrix_rank(block))
    else:
        rank = 0
        rank_machine = 0

    return {
        "max_mass": maximum,
        "min_mass": minimum,
        "admissible_support": admissible,
        "admissible_support_size": int(admissible.size),
        "face_rank": rank,
        "face_dimension": int(admissible.size - rank),
        "face_rank_machine_precision": rank_machine,
        "face_dimension_machine_precision": int(admissible.size - rank_machine),
        "n_lp_failures": int(failures),
        "residual_tolerance": delta,
    }


def null_space_directions(
    A: np.ndarray, support: np.ndarray, rcond: float = RANK_RELATIVE_TOLERANCE
) -> np.ndarray:
    """Basis of ``{d : A[:, support] d = 0}``, the free directions inside a face.

    A non-empty basis is the concrete object behind "``x1 != x2`` but
    ``A x1 = A x2``": moving along any of these directions changes the
    coefficient vector without changing the reconstruction by one part in
    ``1e-15``.
    """
    support = np.asarray(support, dtype=int)
    if support.size == 0:
        return np.zeros((0, 0), dtype=float)
    block = np.asarray(A, dtype=float)[:, support]
    _, singular, vt = np.linalg.svd(block, full_matrices=True)
    cutoff = float(rcond) * (float(singular[0]) if singular.size else 1.0)
    rank = int(np.sum(singular > cutoff))
    return vt[rank:]


# --- ridge --------------------------------------------------------------------


def ridge_alpha_absolute(A: np.ndarray, alpha_relative: float) -> float:
    """The absolute penalty the production code actually applies.

    Production expresses alpha as a fraction of ``trace(A^T A) / n``. The SVD
    reference has to be evaluated at *this* number and not at the relative one,
    or the comparison measures the parameterisation instead of the arithmetic.
    """
    gram = np.asarray(A, dtype=float).T @ np.asarray(A, dtype=float)
    return float(alpha_relative) * float(np.trace(gram)) / float(gram.shape[0])


def ridge_normal_equations(A: np.ndarray, y: np.ndarray, alpha_absolute: float) -> np.ndarray:
    """The production route: ``solve(A^T A + alpha I, A^T y)``, verbatim in form.

    Forming the Gram matrix squares the condition number. On this network
    ``cond(A) ~ 4.7e3``, so ``cond(A^T A) ~ 2.2e7`` before regularisation, and
    the Gram is rank 12 in 44 dimensions -- singular by construction. Whether
    that squaring costs anything *at the alphas actually used* is an empirical
    question, and the SVD reference below is how it gets answered.
    """
    A = np.asarray(A, dtype=float)
    gram = A.T @ A
    regularised = gram + float(alpha_absolute) * np.eye(gram.shape[0])
    return np.linalg.solve(regularised, A.T @ np.asarray(y, dtype=float))


def ridge_svd(A: np.ndarray, y: np.ndarray, alpha_absolute: float) -> np.ndarray:
    """Reference route: ``V diag(s / (s^2 + alpha)) U^T y`` at the identical alpha.

    This is the same estimator, not a different one: for any ``alpha > 0`` the
    filter factors are exactly the solution of the Tikhonov problem. It never
    forms ``A^T A``, so it carries ``cond(A)`` rather than ``cond(A)^2``, which
    makes it the correct reference for the numerical question.

    ``pinv(A) y`` is *not* the reference and is not used: that is the alpha -> 0
    limit, a different estimator, and comparing against it would confuse a
    regularisation effect with a numerical one.
    """
    A = np.asarray(A, dtype=float)
    u, singular, vt = np.linalg.svd(A, full_matrices=False)
    filtered = singular / (singular**2 + float(alpha_absolute))
    return vt.T @ (filtered * (u.T @ np.asarray(y, dtype=float)))


def ridge_objective(A: np.ndarray, y: np.ndarray, x: np.ndarray, alpha_absolute: float) -> float:
    """``||A x - y||^2 + alpha ||x||^2`` -- the quantity both routes minimise."""
    residual = np.asarray(A, dtype=float) @ np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    return float(residual @ residual + float(alpha_absolute) * float(np.asarray(x) @ np.asarray(x)))


# --- nearest signature and the oracle matched filter --------------------------


def nearest_signature_production(A: np.ndarray, y: np.ndarray, noise_sd: float) -> np.ndarray:
    """Reimplementation of the shipped score, for the direct-reproduction check.

    ``(max(a_j^T y, 0))^2 / ||a_j||^2`` on scalar-sigma-whitened data. This is
    *not* a cosine: it carries ``||y||^2`` as a factor. Within a single
    observation row ``||y||`` is a constant, so the ranking is the ranking of
    positive-part cosine -- which is the property the validation checks, rather
    than an equality of values that does not hold and is not claimed.
    """
    A_whitened = np.asarray(A, dtype=float) / float(noise_sd)
    y_whitened = np.asarray(y, dtype=float) / float(noise_sd)
    energy = np.sum(A_whitened**2, axis=0)
    safe = np.where(energy > 0.0, energy, np.inf)
    projection = np.maximum(y_whitened @ A_whitened, 0.0)
    return (projection**2) / safe


def positive_part_cosine(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    """``max(cos(a_j, y), 0)`` -- the ranking the production score is claimed to share."""
    A = np.asarray(A, dtype=float)
    y = np.asarray(y, dtype=float)
    norms = np.linalg.norm(A, axis=0)
    safe = np.where(norms > 0.0, norms, np.inf)
    scale = float(np.linalg.norm(y))
    if scale <= 0.0:
        return np.zeros(A.shape[1], dtype=float)
    return np.maximum((y @ A) / (safe * scale), 0.0)


def oracle_matched_filter(A: np.ndarray, y: np.ndarray, magnitude: float) -> tuple[np.ndarray, np.ndarray]:
    """``argmin_j ||y - q a_j||^2`` at the *true* ``q``.

    Returns ``(objective, score)``. The objective is the quantity being
    minimised; the score is ``max_k r_k - r_j``, which is the shipped contract's
    non-negative, rank-preserving transform of it. Keeping both is what allows
    the objective values and the ranking to be checked independently.
    """
    A = np.asarray(A, dtype=float)
    y = np.asarray(y, dtype=float)
    predicted = float(magnitude) * A
    objective = np.sum((y[:, None] - predicted) ** 2, axis=0)
    return objective, float(np.max(objective)) - objective


def ranking_agreement(
    scores: np.ndarray,
    reference: np.ndarray,
    rtol: float = RANK_TIE_RELATIVE_TOLERANCE,
    higher_is_better: bool = True,
) -> dict:
    """Compare two rankings of the same candidates, up to ties.

    Strict ordering equality is the wrong test for two formulas that compute the
    same quantity by different arithmetic. Where candidates are exactly
    degenerate -- and on this network the structural twins always are -- the two
    formulas tie in different last bits, so ``argsort`` returns different but
    equally valid orders. That is not a disagreement about ranking.

    What *would* be a disagreement is a **discordant pair**: two candidates that
    one score separates by more than ``rtol`` and the other orders the opposite
    way. Those are counted, along with whether the top-1 *set* -- every candidate
    within ``rtol`` of the best -- is the same under both.
    """
    scores = np.asarray(scores, dtype=float)
    reference = np.asarray(reference, dtype=float)
    if not higher_is_better:
        reference = -reference

    scale_s = float(np.max(np.abs(scores))) or 1.0
    scale_r = float(np.max(np.abs(reference))) or 1.0
    gap_s = scores[:, None] - scores[None, :]
    gap_r = reference[:, None] - reference[None, :]
    separated = (np.abs(gap_s) > rtol * scale_s) & (np.abs(gap_r) > rtol * scale_r)
    discordant = separated & (np.sign(gap_s) != np.sign(gap_r))

    top_s = set(np.flatnonzero(scores >= np.max(scores) - rtol * scale_s).tolist())
    top_r = set(np.flatnonzero(reference >= np.max(reference) - rtol * scale_r).tolist())

    order_s = np.argsort(-scores, kind="stable")
    order_r = np.argsort(-reference, kind="stable")
    displacement = np.empty(scores.size, dtype=int)
    displacement[order_s] = np.arange(scores.size)
    reference_position = np.empty(scores.size, dtype=int)
    reference_position[order_r] = np.arange(scores.size)

    return {
        "n_discordant_pairs": int(np.count_nonzero(discordant) // 2),
        "ranking_equivalent_up_to_ties": bool(not discordant.any()),
        "top1_set_matches": bool(top_s == top_r),
        "top1_set_size": int(len(top_s)),
        "strict_order_identical": bool(np.array_equal(order_s, order_r)),
        "max_rank_displacement": int(np.max(np.abs(displacement - reference_position))),
    }


def is_extreme_ray(A: np.ndarray, index: int, tolerance: float = 1e-9) -> dict:
    """Is column ``index`` outside the cone spanned by the other columns?

    This is the exact algebraic characterisation of when the ``LL0`` NNLS optimum
    is unique. If ``a_j = sum_{k != j} c_k a_k`` for some ``c >= 0``, then both
    ``q e_j`` and ``q c`` reconstruct ``y = q a_j`` perfectly and are both
    feasible, so the optimum is a set rather than a point and the true node is
    not identified by the objective. If no such ``c`` exists -- ``a_j`` is an
    extreme ray of the candidate cone -- then ``q e_j`` is the *only* feasible
    exact representation and NNLS recovers the leak with certainty.

    Non-negativity is therefore doing identification work only for the extreme
    rays. Everywhere else it constrains the answer without pinning it down.
    """
    from scipy.optimize import linprog

    A = np.asarray(A, dtype=float)
    others = [k for k in range(A.shape[1]) if k != int(index)]
    target = A[:, int(index)]
    scale = float(np.max(np.abs(target))) or 1.0
    result = linprog(
        np.zeros(len(others)),
        A_eq=A[:, others] / scale,
        b_eq=target / scale,
        bounds=(0.0, None),
        method="highs",
    )
    return {
        "is_extreme_ray": bool(not result.success),
        "conic_representation_found": bool(result.success),
        "lp_status": str(result.message),
    }


# --- localisation readouts ----------------------------------------------------


def ranked_order(scores: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, int, int]:
    """Seeded-tie-break descending order for one score vector.

    Delegates to the frozen benchmark's own tie contract so the object under test
    is the shipped one. A deterministic ``argmax`` is reported alongside it by the
    callers, because Phase 2A's gate used ``argmax`` and its numbers have to stay
    reproducible even though the biased rule is not the one the study ships.
    """
    from research_pipeline.point_set_estimation import ranked_order_with_tiebreak

    order, exact, near = ranked_order_with_tiebreak(np.atleast_2d(scores), rng)
    return order[0], int(exact[0]), int(near[0])


def localisation_readout(
    context: ValidationContext,
    scores: np.ndarray,
    true_index: int,
    rng: np.random.Generator,
) -> dict:
    """The three localisation views, plus rank and distance, for one score vector.

    Raw exact accuracy, degeneracy-aware accuracy and the conditioning tier are
    kept as separate columns rather than as separate runs, so every view is a
    filter over one table and no two views can disagree about which case they
    describe.
    """
    scores = np.asarray(scores, dtype=float)
    order, exact_ties, near_ties = ranked_order(scores, rng)
    top = int(order[0])
    true_node = int(context.candidates[int(true_index)])
    predicted_node = int(context.candidates[top])
    rank = int(np.flatnonzero(order == int(true_index))[0]) + 1
    argmax_node = int(context.candidates[int(np.argmax(scores))])

    return {
        "predicted_node": predicted_node,
        "predicted_node_argmax": argmax_node,
        "exact_correct": bool(predicted_node == true_node),
        "exact_correct_argmax": bool(argmax_node == true_node),
        "degeneracy_aware_correct": bool(context.fold[predicted_node] == context.fold[true_node]),
        "degeneracy_aware_correct_argmax": bool(context.fold[argmax_node] == context.fold[true_node]),
        "true_node_rank": rank,
        "true_node_score": float(scores[int(true_index)]),
        "max_score": float(np.max(scores)),
        "graph_distance_error": float(context.hop[int(true_index), top]),
        "n_exact_ties_at_top": exact_ties,
        "n_near_ties_at_top": near_ties,
    }


def accuracy_views(
    frame: pd.DataFrame,
    taxonomy: pd.DataFrame,
    converged_column: str | None = None,
) -> dict:
    """Raw, degeneracy-aware and tier-conditioned accuracy from one case table.

    ``singleton_conditioned`` restricts to candidates whose structural class has
    one member -- the cases where an exact-node miss cannot be blamed on
    topology. ``separable_conditioned`` restricts further to candidates that are
    also not noise-equivalent, which is the strictest reading and the only one
    where a miss is chargeable to the estimator alone.

    ``converged_column``, when given, adds a parallel set of columns restricted to
    rows where the solver actually converged. Both are reported and neither
    replaces the other: an estimator that fails to return an answer has failed to
    localise, so the unrestricted number is the honest headline, while the
    restricted one is what isolates the estimator's *objective* from its solver.
    """
    merged = frame.merge(taxonomy[["node", "is_structural_singleton", "identifiability_tier"]],
                         left_on="true_node", right_on="node", how="left")
    singleton = merged[merged["is_structural_singleton"]]
    separable = merged[merged["identifiability_tier"] == "separable"]
    extra: dict = {}
    if converged_column is not None:
        converged = merged[merged[converged_column]]
        extra = {
            "n_converged_cases": int(len(converged)),
            "raw_exact_accuracy_converged_only": float(converged["exact_correct"].mean())
            if len(converged)
            else np.nan,
            "degeneracy_aware_accuracy_converged_only": float(
                converged["degeneracy_aware_correct"].mean()
            )
            if len(converged)
            else np.nan,
            "singleton_conditioned_accuracy_converged_only": float(
                converged[converged["is_structural_singleton"]]["exact_correct"].mean()
            )
            if len(converged[converged["is_structural_singleton"]])
            else np.nan,
        }
    return {
        **extra,
        "n_cases": int(len(merged)),
        "raw_exact_accuracy": float(merged["exact_correct"].mean()) if len(merged) else np.nan,
        "degeneracy_aware_accuracy": float(merged["degeneracy_aware_correct"].mean()) if len(merged) else np.nan,
        "singleton_conditioned_accuracy": float(singleton["exact_correct"].mean()) if len(singleton) else np.nan,
        "n_singleton_cases": int(len(singleton)),
        "separable_conditioned_accuracy": float(separable["exact_correct"].mean()) if len(separable) else np.nan,
        "n_separable_cases": int(len(separable)),
        "median_true_node_rank": float(merged["true_node_rank"].median()) if len(merged) else np.nan,
        "mean_true_node_rank": float(merged["true_node_rank"].mean()) if len(merged) else np.nan,
    }
