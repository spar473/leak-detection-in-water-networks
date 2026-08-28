"""Phase 3: a standalone exhaustive nonlinear single-leak point estimator.

Every estimator the study has carried so far consumes the linear surrogate ``A``.
That makes each of them, in different ways, an answer to the question "what does
the linearisation say?" rather than "what does the physics say?" -- and Phase 2B
showed how far apart those can be: on exact matched *linear* data the
non-negative least-squares objective cannot identify 36 of 44 candidates,
including two the sensor network separates perfectly, because most candidate
columns lie inside the cone of the others.

This module asks the physical question directly. For every permitted candidate
``j`` it solves

    q_hat_j = argmin_{q >= 0} || y_obs - f_NL(q e_j) ||^2

with ``f_NL`` the full nonlinear hydraulic solve, and then ranks candidates by
their final nonlinear objective. Three properties are load-bearing and are worth
stating before the code:

**It is exhaustive.** Every candidate is fitted. There is no shortlist, no top-k,
no pre-screen. ``research_pipeline.nonlinear_refinement.NonlinearHydraulicRefiner``
is the existing nonlinear code and is *not* used here precisely because it
refines a ranked shortlist supplied by a linear estimate, which would make its
answers conditional on the estimator this phase exists to be independent of.

**The linear model appears only as a starting value.** ``q0_j = max(0, a_j'y /
||a_j||^2)`` is a per-candidate amplitude guess that makes the inner solve
converge in around twenty function evaluations instead of a hundred. It is
computed for *every* candidate, never used to admit or reject one, and
:func:`exhaustive_nonlinear_estimate` accepts ``A_S=None`` to run without it at
all -- which is how the start-independence check is done.

**Ties are decided by a measured tolerance, not by floating point.** Structurally
equivalent candidates produce objectives that agree to the solver's numerical
floor. Ordering those by raw ``argsort`` reports the low-index member every time
and manufactures a precision the arithmetic does not have. Phase 2A measured that
floor at ``3.5e-10`` relative and set the tie tolerance at ``1e-9``;
:func:`rank_with_tie_blocks` groups candidates into blocks at that tolerance
*before* any selection happens, and the seeded tie-break then chooses uniformly
inside the winning block.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares

#: Relative-residual tolerance below which two candidate objectives cannot
#: honestly be ordered. Derived in Phase 2A from the solver's own numerical
#: reproducibility -- the same physical question asked three irrelevant ways
#: spreads by ``3.5e-10`` relative at the validated tolerance -- with a safety
#: factor of about three. It is measured from numerics and never from estimator
#: outcomes, and it is not a tunable of this phase.
NONLINEAR_TIE_TOLERANCE: float = 1e-9

#: Termination tolerances for the inner 1-D fit. Both are far below the tie
#: tolerance, so the optimiser is never the thing that decides a ranking.
INNER_XTOL: float = 1e-15
INNER_FTOL: float = 1e-15

#: Relative tolerance for the bounded fallback minimiser, used only when the
#: trust-region solve cannot return an answer at all.
#:
#: ``least_squares(method='trf')`` cannot terminate at a *boundary* optimum here.
#: TRF scales the gradient by ``d = sqrt(x - lb)``, which goes to zero as the
#: iterate approaches ``q = 0``, and the trust-radius update divides by its norm:
#: ``Delta / 0`` overflows to infinity, the augmented Jacobian fills with NaN and
#: the SVD inside the step computation raises ``ValueError: array must not contain
#: infs or NaNs``. The optimality-based exit that would normally stop the
#: iteration first is disabled, because ``gtol=None`` is set deliberately above so
#: that the optimiser never decides a ranking by stopping early.
#:
#: The objective is not pathological there -- the parameterisation is. When
#: ``a_j' y <= 0`` the linear profile says the candidate is anti-correlated with
#: the observation, and because the hydraulic response is monotone in ``q`` the
#: derivative ``-2 (y - f(q)) . f'(q)`` is then positive for every ``q > 0``: the
#: objective increases away from zero and the constrained minimiser *is* ``q = 0``.
#: The answer exists and is easy; only TRF cannot report it.
#:
#: Rather than change the termination contract Phase 3 validated, the solve is
#: guarded: on a raise or a non-finite result the same bounded problem is re-solved
#: with ``minimize_scalar(method='bounded')`` -- Brent on ``[0, q_max]``, which has
#: no boundary parameterisation and needs no derivative. The fallback fires only
#: where TRF produced no answer at all, so it can never disagree with a successful
#: TRF solve, and ``used_bounded_fallback`` travels on the fit so the affected fits
#: are countable instead of invisible.
#:
#: Phase 3 is unaffected: on clean nonlinear observations ``a_j' y > 0`` for every
#: candidate, no fit reaches a boundary optimum, and the guard never fires. The
#: defect first appears in the noisy cells of Phase 4, where noise can flip the
#: sign of ``a_j' y`` for a weak or anti-aligned column.
BOUNDED_FALLBACK_STATUS: int = -2

#: Continuity residual, as a fraction of total consumer demand, above which a
#: hydraulic solve is not fit to carry an objective value.
#:
#: Neither reading the solver already provides can be used for this. The
#: production criterion is ``residual < tolerance`` with ``tolerance = 1e-3`` in
#: m^3/s, and total consumer demand on this network is ``4.8e-4`` to ``9.3e-4``
#: m^3/s -- so the tolerance is *larger than the entire flow through the network*
#: and a solve can be 100% wrong on mass balance and still pass. The raw MINPACK
#: flag has the opposite problem: at ``root_tolerance = 1e-14`` it is false on
#: solves whose residual is ``1e-16``.
#:
#: Measured over 79,332 solves (3 states x 44 candidates x 601 magnitudes spanning
#: ``[0, 0.30 D]``):
#:
#: =========================================  ======
#: solves with relative continuity > 1e-9      48 (0.061%)
#: of those, caught by ``residual > 1e-3``      0
#: solves with a false ``converged`` flag      23,473 (29.6%)
#: largest relative continuity among passes    2.8e-11
#: smallest relative continuity among fails    1.7e-5
#: =========================================  ======
#:
#: The two populations are separated by **six orders of magnitude** with nothing
#: in between, so any threshold from ``1e-10`` to ``1e-6`` classifies identically
#: and ``1e-9`` is not a tuned number. Failures are isolated magnitudes on a
#: handful of nodes -- 36, 43, 30, 9, 32, 38 -- where the warm-started ``hybr``
#: solve stalls; 25 of the 48 sit inside the study magnitude range, so there is no
#: safe window to restrict the search to.
#:
#: No study magnitude in any state produces one, so the *generated* observations
#: are clean and only the estimator's inner search is exposed.
RELATIVE_CONTINUITY_TOLERANCE: float = 1e-9


@dataclass
class CandidateFit:
    """The result of fitting one candidate node to one observation."""

    node: int
    candidate_index: int
    q_initial: float
    #: True when the trust-region solve could not return an answer and the bounded
    #: fallback minimiser answered instead. See ``BOUNDED_FALLBACK_STATUS``.
    used_bounded_fallback: bool
    q_hat: float
    objective: float
    residual_norm: float
    relative_residual: float
    status: int
    message: str
    converged: bool
    n_function_evaluations: int
    n_hydraulic_flag_failures: int
    n_hydraulic_residual_failures: int
    #: Evaluations whose continuity residual exceeded
    #: ``RELATIVE_CONTINUITY_TOLERANCE`` of total consumer demand. This is the
    #: reading that actually detects a failed solve; the two above are the
    #: solver's own, and are kept because they disagree with it in both
    #: directions.
    n_hydraulic_relative_failures: int
    max_relative_continuity: float
    max_hydraulic_residual: float
    final_hydraulic_residual: float
    final_solve_converged_by_residual: bool
    #: True when a re-run from a neutral start was *attempted* because the first
    #: attempt evaluated an unacceptable solve. Attempted, not kept: a retry that
    #: also lands on a bad solve leaves the original answer in place, and a flag
    #: that only marked the kept ones would under-report the exposure.
    refit_attempted: bool = False
    #: True when the retry's answer is the one returned.
    refit_answer_kept: bool = False

    @property
    def hydraulically_acceptable(self) -> bool:
        """Did every solve behind this fit satisfy the relative criterion?"""
        return self.n_hydraulic_relative_failures == 0


@dataclass
class NonlinearEstimate:
    """An exhaustive inversion of one observation over the whole candidate set."""

    fits: list[CandidateFit]
    candidates: list[int]
    observation_norm: float
    tie_tolerance: float
    relative_residuals: np.ndarray = field(init=False)
    objectives: np.ndarray = field(init=False)
    order: np.ndarray = field(init=False)
    tie_blocks: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.relative_residuals = np.array([fit.relative_residual for fit in self.fits], dtype=float)
        self.objectives = np.array([fit.objective for fit in self.fits], dtype=float)
        self.order, self.tie_blocks = rank_with_tie_blocks(
            self.relative_residuals, self.tie_tolerance
        )

    @property
    def tie_set(self) -> np.ndarray:
        """Candidate indices in the winning tie block."""
        return np.flatnonzero(self.tie_blocks == 0)

    @property
    def best_relative_residual(self) -> float:
        return float(np.min(self.relative_residuals))

    def margin_to_next_distinguishable(self) -> float:
        """Relative-residual gap between the winning block and the next one.

        Reported against the *next distinguishable* candidate rather than the
        second-best one, because the second-best is often a structural twin whose
        gap is machine noise and carries no information about how confident the
        estimate is.
        """
        outside = self.relative_residuals[self.tie_blocks > 0]
        if outside.size == 0:
            return float("nan")
        return float(np.min(outside) - self.best_relative_residual)

    def select(self, rng: np.random.Generator) -> int:
        """Seeded uniform selection *inside* the winning tie block."""
        tied = self.tie_set
        return int(tied[rng.integers(tied.size)])

    def total_function_evaluations(self) -> int:
        return int(sum(fit.n_function_evaluations for fit in self.fits))

    def total_bounded_fallbacks(self) -> int:
        """Fits answered by the bounded fallback because TRF could not finish."""
        return int(sum(1 for fit in self.fits if fit.used_bounded_fallback))

    def total_hydraulic_flag_failures(self) -> int:
        return int(sum(fit.n_hydraulic_flag_failures for fit in self.fits))

    def total_hydraulic_residual_failures(self) -> int:
        return int(sum(fit.n_hydraulic_residual_failures for fit in self.fits))

    def total_hydraulic_relative_failures(self) -> int:
        """Evaluations that failed the relative continuity criterion."""
        return int(sum(fit.n_hydraulic_relative_failures for fit in self.fits))

    def total_refits_attempted(self) -> int:
        """Fits re-run because their first attempt evaluated a bad solve."""
        return int(sum(1 for fit in self.fits if fit.refit_attempted))

    def total_refits_kept(self) -> int:
        """Fits where the re-run's answer replaced the first attempt's."""
        return int(sum(1 for fit in self.fits if fit.refit_answer_kept))

    def max_relative_continuity(self) -> float:
        return float(max(fit.max_relative_continuity for fit in self.fits))

    def n_unacceptable_fits(self) -> int:
        """Fits still resting on an unacceptable solve after the re-fit."""
        return int(sum(1 for fit in self.fits if not fit.hydraulically_acceptable))

    def max_hydraulic_residual(self) -> float:
        return float(max(fit.max_hydraulic_residual for fit in self.fits))


# --- the inner 1-D fit ---------------------------------------------------------


def _bounded_fallback(residual, upper: float):
    """Derivative-free bounded minimisation of the same 1-D objective.

    ``minimize_scalar(method='bounded')`` is Brent's method on ``[0, q_max]``. It
    parameterises the interval directly instead of through a boundary-scaled
    gradient, so a minimiser sitting exactly on an endpoint is an ordinary answer
    for it. The objective it is handed is assembled from the identical residual
    closure TRF was given, so the two routes minimise the same function.

    Both endpoints are compared against Brent's interior answer before returning.
    Brent never lands exactly on an endpoint, and the constrained optimum of this
    objective is frequently *at* zero; returning a point ``1e-12`` away from it
    would leave a spurious residual difference in a ranking that is read at
    ``1e-9``.

    Accuracy note: ``fminbound`` stops on ``sqrt(eps)*|x| + xatol/3``, so on an
    *interior* minimum it recovers ``q`` to about ``1e-9`` relative and the
    objective to about ``1e-10`` relative -- an order inside the tie tolerance, but
    five orders short of what the trust-region route achieves. That is inherent to
    derivative-free minimisation of a locally quadratic objective and it does not
    bite here, because the fallback fires only where the optimum is *at* the
    boundary and the endpoint comparison then returns it exactly.
    """
    from scipy.optimize import minimize_scalar

    def objective(magnitude: float) -> float:
        value = residual(np.array([float(magnitude)]))
        return float(value @ value)

    bound = float(upper) if np.isfinite(upper) else 1.0
    # Brent's default xatol is 1e-5 *absolute*, which on a bound of 7e-3 leaves an
    # answer accurate to three digits and a residual four orders above the tie
    # tolerance the ranking is read at. Scaling it by the bound puts the fallback
    # at the same precision as the trust-region route it stands in for.
    result = minimize_scalar(
        objective,
        bounds=(0.0, bound),
        method="bounded",
        options={"xatol": INNER_XTOL * max(bound, 1.0), "maxiter": 200},
    )
    candidates = [float(np.clip(result.x, 0.0, bound)), 0.0, bound]
    values = [objective(value) for value in candidates]
    q_hat = float(candidates[int(np.argmin(values))])
    return (
        q_hat,
        residual(np.array([q_hat])),
        BOUNDED_FALLBACK_STATUS,
        "bounded fallback: the trust-region solve could not terminate at the boundary optimum",
        bool(result.success),
    )


def fit_candidate(
    probe,
    node: int,
    candidate_index: int,
    observation: np.ndarray,
    initial_magnitude: float,
    observation_norm: float | None = None,
    max_magnitude: float | None = None,
    continuity_scale: float | None = None,
) -> CandidateFit:
    """Solve ``min_{q >= 0} ||observation - f_NL(q e_node)||^2`` for one candidate.

    The residual function is evaluated by a full nonlinear hydraulic solve, and
    every solve's convergence flag is inspected rather than assumed: a fit that
    reached a small residual through non-converged forward solves is not a valid
    fit, and the count travels with the result so that can be checked instead of
    hoped for.

    ``scipy.optimize.least_squares`` on a bounded scalar is a trust-region
    reflective solve, which is a local method. Whether that matters is an
    empirical question about the shape of this particular objective, and the
    runner answers it by scanning the same objective on a grid and comparing --
    universally at the headline magnitude, densely for the representative cases.
    """
    observation = np.asarray(observation, dtype=float)
    scale = float(observation_norm if observation_norm is not None else np.linalg.norm(observation))
    solver_tolerance = float(getattr(probe.solver, "tolerance", 1e-3))
    scale_flow = float(continuity_scale) if continuity_scale else 0.0
    counters = {
        "evaluations": 0,
        "flag_failures": 0,
        "residual_failures": 0,
        "relative_failures": 0,
        "max_residual": 0.0,
        "max_relative": 0.0,
    }

    def residual(parameters: np.ndarray) -> np.ndarray:
        counters["evaluations"] += 1
        magnitude = max(float(parameters[0]), 0.0)
        difference, solution = probe.full_heads(int(node), magnitude)
        # Two convergence readings are kept, and they disagree at the validated
        # tolerance. The solver's own flag is ``result.success and residual <
        # tolerance``; at ``root_tolerance = 1e-14`` MINPACK's hybr routinely
        # returns "xtol is too small, no further improvement is possible" and so
        # ``success = False`` on a solve whose continuity residual is ~5e-17 --
        # six orders inside the tolerance it is being judged against. The flag is
        # therefore pessimistic rather than wrong, and the residual is the
        # physically meaningful criterion. Both are counted so the distinction is
        # visible in the tables instead of being decided here.
        hydraulic_residual = float(solution.get("residual", np.nan))
        counters["max_residual"] = max(counters["max_residual"], hydraulic_residual)
        if not solution.get("converged", False):
            counters["flag_failures"] += 1
        if not (hydraulic_residual < solver_tolerance):
            counters["residual_failures"] += 1
        if scale_flow > 0.0:
            relative = hydraulic_residual / scale_flow
            counters["max_relative"] = max(counters["max_relative"], relative)
            if not (relative < RELATIVE_CONTINUITY_TOLERANCE):
                counters["relative_failures"] += 1
        return difference[probe.sensor_nodes] - observation

    upper = float(max_magnitude) if max_magnitude is not None else np.inf
    used_fallback = False
    try:
        # The boundary failure announces itself as a cascade of overflow and
        # invalid-value RuntimeWarnings from inside TRF's step computation before
        # it raises. They are the symptom, not additional information, and at the
        # scale of this experiment they would bury the run log. The raise itself
        # is what is acted on, and it is not suppressed.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            result = least_squares(
                residual,
                x0=[float(np.clip(initial_magnitude, 0.0, upper))],
                bounds=([0.0], [upper]),
                xtol=INNER_XTOL,
                ftol=INNER_FTOL,
                gtol=None,
            )
        q_hat = float(result.x[0])
        fun = np.asarray(result.fun, dtype=float)
        status, message, converged = int(result.status), str(result.message), bool(result.success)
        if not np.isfinite(q_hat) or not np.all(np.isfinite(fun)):
            raise ValueError("trust-region solve returned a non-finite result")
    except ValueError:
        # See BOUNDED_FALLBACK_STATUS: TRF cannot terminate at a boundary optimum
        # while gtol is disabled. Re-solve the identical bounded problem
        # derivative-free rather than relax a tolerance Phase 3 validated.
        used_fallback = True
        q_hat, fun, status, message, converged = _bounded_fallback(residual, upper)

    residual_norm = float(np.linalg.norm(fun))
    # The solve that actually produced the answer, judged on its own residual.
    _, final_solution = probe.full_heads(int(node), max(q_hat, 0.0))
    final_residual = float(final_solution.get("residual", np.nan))
    return CandidateFit(
        node=int(node),
        candidate_index=int(candidate_index),
        q_initial=float(initial_magnitude),
        used_bounded_fallback=used_fallback,
        q_hat=q_hat,
        objective=float(residual_norm**2),
        residual_norm=residual_norm,
        relative_residual=float(residual_norm / scale) if scale > 0.0 else float("nan"),
        status=status,
        message=message,
        converged=converged,
        n_function_evaluations=int(counters["evaluations"]),
        n_hydraulic_flag_failures=int(counters["flag_failures"]),
        n_hydraulic_residual_failures=int(counters["residual_failures"]),
        n_hydraulic_relative_failures=int(counters["relative_failures"]),
        max_relative_continuity=float(counters["max_relative"]),
        max_hydraulic_residual=float(counters["max_residual"]),
        final_hydraulic_residual=final_residual,
        final_solve_converged_by_residual=bool(final_residual < solver_tolerance),
    )


def _fit_with_retry(
    probe,
    node: int,
    candidate_index: int,
    observation: np.ndarray,
    start: float,
    observation_norm: float,
    max_magnitude: float | None,
    continuity_scale: float | None,
    fallback_start: float,
) -> CandidateFit:
    """Fit one candidate, re-running from a neutral start if a solve was bad.

    Roughly one solve in 1600 stalls at an isolated magnitude (see
    ``RELATIVE_CONTINUITY_TOLERANCE``). Usually that lands on a hopeless candidate
    and changes nothing -- Phase 3's gate contained four such fits, all ranked 7th
    or worse, none in a winning tie block. But when it lands on the *starting
    point* of a fit it is fatal to that fit: the trust-region solve computes its
    finite-difference Jacobian from the corrupted solve, rejects every step and
    terminates on ``xtol`` essentially where it began. Measured on one Phase 5
    case, the true node fitted to its own noise-free observation returned a 5.3%
    relative residual instead of ``1e-15`` and fell to rank 18 of 44.

    The retry starts from ``fallback_start`` instead of the linear projection.
    Phase 3 established that the two starts give identical answers on every fit
    that converges, so this changes nothing except which magnitudes get evaluated
    on the way -- which is exactly the thing that went wrong. The better fit is
    chosen on acceptability first and objective second, and never on whether it
    identifies the true node.
    """
    first = fit_candidate(
        probe, node, candidate_index, observation, start,
        observation_norm=observation_norm, max_magnitude=max_magnitude,
        continuity_scale=continuity_scale,
    )
    if first.hydraulically_acceptable or continuity_scale is None:
        return first

    second = fit_candidate(
        probe, node, candidate_index, observation, fallback_start,
        observation_norm=observation_norm, max_magnitude=max_magnitude,
        continuity_scale=continuity_scale,
    )
    first.refit_attempted = True
    second.refit_attempted = True

    if second.hydraulically_acceptable:
        chosen = second
    elif first.hydraulically_acceptable:
        chosen = first
    else:
        # Neither is clean -- which happens when the bad magnitudes form a band
        # rather than a point, as they do on node 36. Keep the better objective
        # and leave the fit flagged unacceptable, so it stays visible in the
        # tables instead of being quietly reported as a normal fit.
        chosen = second if second.objective < first.objective else first
    chosen.refit_answer_kept = chosen is second
    return chosen


def linear_start_magnitudes(A_S: np.ndarray, observation: np.ndarray) -> np.ndarray:
    """Per-candidate least-squares amplitude on the linear surrogate, clipped at zero.

    This is a *starting value only*. It is computed for every candidate, so it
    cannot act as a filter, and the estimator runs without it when ``A_S`` is not
    supplied. Its only job is to spare the inner solve a dozen function
    evaluations of bracketing.
    """
    A_S = np.asarray(A_S, dtype=float)
    observation = np.asarray(observation, dtype=float)
    energy = np.sum(A_S**2, axis=0)
    safe = np.where(energy > 0.0, energy, np.inf)
    return np.maximum((observation @ A_S) / safe, 0.0)


def exhaustive_nonlinear_estimate(
    probe,
    candidates: list[int],
    observation: np.ndarray,
    A_S: np.ndarray | None = None,
    default_start: float = 0.0,
    tie_tolerance: float = NONLINEAR_TIE_TOLERANCE,
    max_magnitude: float | None = None,
    continuity_scale: float | None = None,
) -> NonlinearEstimate:
    """Fit **every** candidate node and rank them by final nonlinear objective.

    ``A_S`` supplies starting values only. Passing ``None`` starts every candidate
    from ``default_start`` instead, which is how the runner shows that the answer
    does not depend on the linear model.
    """
    candidates = [int(node) for node in candidates]
    observation = np.asarray(observation, dtype=float)
    scale = float(np.linalg.norm(observation))
    starts = (
        linear_start_magnitudes(A_S, observation)
        if A_S is not None
        else np.full(len(candidates), float(default_start))
    )

    if continuity_scale is None:
        demands = np.asarray(getattr(probe, "demands", []), dtype=float)
        continuity_scale = float(np.sum(demands[1:])) if demands.size > 1 else None

    fits = [
        _fit_with_retry(
            probe,
            node,
            index,
            observation,
            float(starts[index]),
            scale,
            max_magnitude,
            continuity_scale,
            float(default_start),
        )
        for index, node in enumerate(candidates)
    ]
    return NonlinearEstimate(
        fits=fits,
        candidates=candidates,
        observation_norm=scale,
        tie_tolerance=float(tie_tolerance),
    )


# --- the tie contract ----------------------------------------------------------


def rank_with_tie_blocks(
    relative_residuals: np.ndarray,
    tolerance: float = NONLINEAR_TIE_TOLERANCE,
) -> tuple[np.ndarray, np.ndarray]:
    """Order candidates ascending by residual, grouped into indistinguishable blocks.

    Returns ``(order, block_id)``. Block 0 is the winning set. A block is opened at
    the best not-yet-assigned candidate and absorbs every candidate within
    ``tolerance`` **of that block's own minimum** -- not of its running edge. The
    distinction matters: a chained single-linkage rule would let a sequence of
    candidates each within tolerance of the last merge into one block spanning
    far more than the tolerance, which would silently declare distinguishable
    candidates tied.

    The grouping happens before any selection, so the seeded tie-break never sees
    the raw floating-point ordering of an indistinguishable block.
    """
    values = np.asarray(relative_residuals, dtype=float)
    order = np.argsort(values, kind="stable")
    blocks = np.full(values.size, -1, dtype=int)

    block = -1
    anchor = np.inf
    for index in order:
        if values[index] > anchor + float(tolerance):
            anchor = float(values[index])
            block += 1
        elif block < 0:
            anchor = float(values[index])
            block = 0
        blocks[index] = block
    # Re-sort so that within a block the order is stable but carries no meaning.
    order = np.lexsort((values, blocks))
    return order, blocks


def tie_block_respects_classes(
    tie_set: np.ndarray,
    candidates: list[int],
    fold: dict[int, int],
) -> bool:
    """Is the winning tie block a union of *complete* structural classes?

    Structurally equivalent candidates are observationally identical under the
    full nonlinear model, so a tie block that contains one member of a class and
    not another is evidence that the tolerance is too tight, that the solver is
    not converging equally on both, or that the class definition is wrong. Any of
    those is a finding; none of them should pass silently.
    """
    present = {int(candidates[int(index)]) for index in np.asarray(tie_set, dtype=int)}
    required: set[int] = set()
    for node in present:
        required |= {other for other in candidates if fold[int(other)] == fold[int(node)]}
    return present == required


def seeded_prediction(
    estimate: NonlinearEstimate,
    rng: np.random.Generator,
) -> tuple[int, np.ndarray]:
    """Return ``(predicted_node, tie_set_nodes)`` under the seeded tie contract."""
    tied = estimate.tie_set
    chosen = estimate.select(rng)
    return int(estimate.candidates[chosen]), np.array(
        [int(estimate.candidates[int(index)]) for index in tied], dtype=int
    )


# --- independent validation of the inner optimisation --------------------------


def magnitude_scan(
    probe,
    node: int,
    observation: np.ndarray,
    magnitudes: np.ndarray,
) -> np.ndarray:
    """Evaluate ``||observation - f_NL(q e_node)||^2`` on a supplied grid.

    Deliberately shares no code with the optimiser beyond the forward model, so
    that agreement between the two is evidence rather than tautology.
    """
    observation = np.asarray(observation, dtype=float)
    values = np.empty(np.size(magnitudes), dtype=float)
    for index, magnitude in enumerate(np.ravel(magnitudes)):
        difference, _ = probe.full_heads(int(node), max(float(magnitude), 0.0))
        residual = difference[probe.sensor_nodes] - observation
        values[index] = float(residual @ residual)
    return values


def refine_scan_minimum(
    probe,
    node: int,
    observation: np.ndarray,
    magnitudes: np.ndarray,
    values: np.ndarray,
) -> tuple[float, float]:
    """Golden-section refinement of the best bracket found by a coarse scan.

    Returns ``(q_star, objective)``. This exists so the scan can be compared to
    the optimiser at the optimiser's own precision rather than at the grid's: a
    coarse grid always loses, and a comparison that only shows that would prove
    nothing about whether the optimiser found the true minimum.
    """
    grid = np.ravel(np.asarray(magnitudes, dtype=float))
    values = np.ravel(np.asarray(values, dtype=float))
    best = int(np.argmin(values))
    low = grid[max(best - 1, 0)]
    high = grid[min(best + 1, grid.size - 1)]
    if high <= low:
        return float(grid[best]), float(values[best])

    golden = (np.sqrt(5.0) - 1.0) / 2.0
    left = high - golden * (high - low)
    right = low + golden * (high - low)
    f_left = magnitude_scan(probe, node, observation, [left])[0]
    f_right = magnitude_scan(probe, node, observation, [right])[0]
    for _ in range(80):
        if high - low <= 1e-16 * max(abs(high), 1.0):
            break
        if f_left < f_right:
            high, right, f_right = right, left, f_left
            left = high - golden * (high - low)
            f_left = magnitude_scan(probe, node, observation, [left])[0]
        else:
            low, left, f_left = left, right, f_right
            right = low + golden * (high - low)
            f_right = magnitude_scan(probe, node, observation, [right])[0]
    q_star = 0.5 * (low + high)
    return float(q_star), float(magnitude_scan(probe, node, observation, [q_star])[0])
