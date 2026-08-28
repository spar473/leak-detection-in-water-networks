"""Phase 4: the integrated eight-cell point-estimation experiment.

Phases 1-3 validated three things separately: that the sensitivity construction
and the nonlinear forward model are numerically trustworthy, that each linear
estimator solves the objective it claims to, and that a standalone exhaustive
nonlinear estimator recovers everything the sensor layout can distinguish. What
none of them measured is *how much of the localisation error in a realistic
condition comes from which source*, because each phase held two of the three
error terms at zero.

This module is the controlled experiment that separates them. Two binary factors
-- how the measurement is generated (linear surrogate vs full hydraulics) and how
it is inverted (linear estimators vs the nonlinear one-sparse estimator) -- cross
with measurement noise to give eight cells:

======  ==============  =============  ======  =========================================
Cell    Generation      Inversion      Noise   Isolates
======  ==============  =============  ======  =========================================
LL0     ``y = A x``     linear         no      estimator objective + sensor layout alone
LLN     ``y = A x``     linear         yes     + measurement noise, nothing else
LN0     ``y = A x``     nonlinear      no      deliberate off-diagonal model mismatch
LNN     ``y = A x``     nonlinear      yes     off-diagonal mismatch + noise
NL0     ``y = f_NL(x)`` linear         no      + hydraulic linearisation, nothing else
NLN     ``y = f_NL(x)`` linear         yes     linearisation + noise (realistic linear)
NN0     ``y = f_NL(x)`` nonlinear      no      matched nonlinear -- the Phase 3 gate
NNN     ``y = f_NL(x)`` nonlinear      yes     matched nonlinear + noise (realistic NL)
======  ==============  =============  ======  =========================================

Three properties make the differences between cells readable as *causes* rather
than as differences between eight separate studies, and all three are enforced
here rather than left to the caller:

**One set of hydraulic cases.** A case is ``(state, true node, magnitude
fraction, replicate)``. Both clean observations -- linear and nonlinear -- are
generated once per case from the same state, the same leak node and the same
magnitude, and every cell that needs one is handed that object. A cell cannot
quietly draw a different leak.

**One noise realisation per case.** :func:`measurement_noise` is keyed by the
case and *not* by the cell, so ``LLN``, ``LNN``, ``NLN`` and ``NNN`` add the
bit-identical vector to their respective clean observations. A difference between
two noisy cells is therefore a difference in the observation model or the
inverse model, never a difference in which numbers came out of the generator.

**One tie-break stream per (case, method).** :func:`tie_generator` is likewise
keyed by the case and the estimator but not by the cell, so the same estimator
resolves an identical tie identically in every cell it appears in.

Parameter mismatch is not merely switched off: each state carries exactly one
parameter set, which is used both to build ``A`` and to run the nonlinear
generator, so there is no second array for a mismatch to exist between.
:func:`mismatch_assertion` records that as a checkable fact rather than a claim.

Nothing validated earlier is rebuilt here. The Jacobian is Phase 2A's (forward
difference, ``epsilon = 1e-5``, ``root_tolerance = 1e-14``), the linear
estimators are the shipped :mod:`research_pipeline.point_set_estimation` scoring
routes, the nonlinear estimator and its ``1e-9`` tie tolerance are Phase 3's, the
identifiability tiers are read from Phase 2B's persisted taxonomy rather than
recomputed, and the ridge/lasso penalties are the frozen ones.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import pandas as pd

from research_pipeline import estimator_validation as ev
from research_pipeline.nonlinear_estimation import RELATIVE_CONTINUITY_TOLERANCE

# --- the experimental matrix ---------------------------------------------------


@dataclass(frozen=True)
class CellSpec:
    """One cell of the generation x inversion x noise design."""

    cell_id: str
    generation_model: str
    inversion_model: str
    noise_enabled: bool
    description: str


CELLS: tuple[CellSpec, ...] = (
    CellSpec("LL0", "linear", "linear", False,
             "linear generation, linear inversion, noise-free -- matched linear ideal"),
    CellSpec("LLN", "linear", "linear", True,
             "linear generation, linear inversion, noisy -- pure measurement-noise effect"),
    CellSpec("LN0", "linear", "nonlinear", False,
             "linear generation, nonlinear inversion, noise-free -- off-diagonal model mismatch"),
    CellSpec("LNN", "linear", "nonlinear", True,
             "linear generation, nonlinear inversion, noisy -- off-diagonal mismatch plus noise"),
    CellSpec("NL0", "nonlinear", "linear", False,
             "nonlinear generation, linear inversion, noise-free -- pure linearisation effect"),
    CellSpec("NLN", "nonlinear", "linear", True,
             "nonlinear generation, linear inversion, noisy -- realistic linear-inverse condition"),
    CellSpec("NN0", "nonlinear", "nonlinear", False,
             "nonlinear generation, nonlinear inversion, noise-free -- Phase 3 matched gate"),
    CellSpec("NNN", "nonlinear", "nonlinear", True,
             "nonlinear generation, nonlinear inversion, noisy -- principal nonlinear benchmark"),
)

CELL_BY_ID: dict[str, CellSpec] = {cell.cell_id: cell for cell in CELLS}

#: Linear point estimators carried forward from the frozen study, in the order
#: their tie-break streams are keyed by. Appending to this tuple is safe;
#: reordering it would silently change every tie-break in the study.
LINEAR_METHODS: tuple[str, ...] = (
    "nearest_signature",
    "oracle_ml",
    "nnls_bvls",
    "ridge",
    "lasso",
)

#: The Phase 3 estimator. Named separately because it is the *only* estimator in
#: the nonlinear-inversion cells, and because the controlled linear-vs-nonlinear
#: comparison pairs it specifically with ``nearest_signature``: both assume one
#: leak, search all candidates, and profile the magnitude out per candidate.
NONLINEAR_METHOD: str = "nonlinear_one_sparse"

METHOD_ORDER: tuple[str, ...] = (*LINEAR_METHODS, NONLINEAR_METHOD)
METHOD_INDEX: dict[str, int] = {name: index for index, name in enumerate(METHOD_ORDER)}

#: Readable labels for figures and tables. Kept beside the identifiers so a plot
#: cannot drift from the column it is drawn from.
METHOD_LABELS: dict[str, str] = {
    "nearest_signature": "Nearest signature",
    "oracle_ml": "Oracle matched filter",
    "nnls_bvls": "NNLS / BVLS",
    "ridge": "Ridge",
    "lasso": "LASSO",
    NONLINEAR_METHOD: "Nonlinear one-sparse",
}

CELL_LABELS: dict[str, str] = {
    "LL0": "LL0 - linear truth, linear inverse, clean",
    "LLN": "LLN - linear truth, linear inverse, noisy",
    "LN0": "LN0 - linear truth, nonlinear inverse, clean",
    "LNN": "LNN - linear truth, nonlinear inverse, noisy",
    "NL0": "NL0 - nonlinear truth, linear inverse, clean",
    "NLN": "NLN - nonlinear truth, linear inverse, noisy",
    "NN0": "NN0 - nonlinear truth, nonlinear inverse, clean",
    "NNN": "NNN - nonlinear truth, nonlinear inverse, noisy",
}

#: Replicate index used for the noise-free cells. Negative so it can never
#: collide with a real replicate and so a bug that mixes the two is visible.
CLEAN_REPLICATE: int = -1


# --- configuration -------------------------------------------------------------


@dataclass(frozen=True)
class MatrixConfig:
    """Everything the runner needs, recorded verbatim into the run manifest.

    Every value here is inherited from a phase that validated it. The two that
    are *choices* of this phase are ``state_ids`` and ``n_noise_replicates``, and
    both are stated in the manifest rather than defaulted silently.
    """

    dataset: str = "titahi_bay_gloaming_hill_n45_sensors12"
    magnitude_fractions: tuple[float, ...] = (0.05, 0.10, 0.20)
    n_noise_replicates: int = 30
    state_ids: tuple[str, ...] = ("base",)

    # --- frozen from Phase 2A / the point-versus-set study ---
    noise_sd: float = ev.SENSOR_NOISE_SD
    study_seed: int = 20260814
    tiebreak_seed: int = ev.TIEBREAK_SEED
    state_design_seed: int = 20260814
    epsilon: float = ev.PRODUCTION_EPSILON
    finite_difference_scheme: str = ev.PRODUCTION_SCHEME
    jacobian_root_tolerance: float = ev.VALIDATED_ROOT_TOLERANCE
    solver_tolerance: float = ev.PRODUCTION_SOLVER_TOLERANCE
    solver_relax: float = 0.4

    # --- frozen from Phase 3 ---
    nonlinear_root_tolerance: float = ev.VALIDATED_ROOT_TOLERANCE
    max_magnitude_multiple: float = 10.0
    nonlinear_tie_tolerance: float = 1e-9

    # --- estimator configuration, frozen from the benchmark ---
    column_scaling: str = "raw"
    solver_variant: str = "repaired"
    ridge_alpha_relative: float = ev.FROZEN_RIDGE_ALPHA_RELATIVE["raw"]
    lasso_alpha: float = ev.FROZEN_LASSO_ALPHA["raw"]
    linear_methods: tuple[str, ...] = LINEAR_METHODS
    cell_ids: tuple[str, ...] = tuple(cell.cell_id for cell in CELLS)

    def cells(self) -> tuple[CellSpec, ...]:
        return tuple(CELL_BY_ID[cell_id] for cell_id in self.cell_ids)

    def score_config(self):
        """The shipped :class:`ScoreConfig` this run's linear cells are scored with."""
        from research_pipeline import point_set_estimation as pse

        return pse.ScoreConfig(
            noise_sd=float(self.noise_sd),
            ridge_alpha_relative=float(self.ridge_alpha_relative),
            lasso_alpha=float(self.lasso_alpha),
            column_scaling=str(self.column_scaling),
            solver_variant=str(self.solver_variant),
        )

    def as_dict(self) -> dict:
        return {
            "dataset": self.dataset,
            "magnitude_fractions": [float(f) for f in self.magnitude_fractions],
            "n_noise_replicates": int(self.n_noise_replicates),
            "state_ids": list(self.state_ids),
            "cell_ids": list(self.cell_ids),
            "linear_methods": list(self.linear_methods),
            "nonlinear_method": NONLINEAR_METHOD,
            "noise_sd_m": float(self.noise_sd),
            "noise_model": "isotropic Gaussian, scalar sigma, additive on sensor head residuals",
            "study_seed": int(self.study_seed),
            "tiebreak_seed": int(self.tiebreak_seed),
            "state_design_seed": int(self.state_design_seed),
            "rng_scheme_noise": (
                "default_rng([study_seed, crc32(state_id), true_node, fraction_index, replicate]) "
                "-- deliberately NOT keyed by cell, so paired noisy cells share epsilon_noise bitwise"
            ),
            "rng_scheme_tiebreak": (
                "default_rng([tiebreak_seed, crc32(state_id), true_node, fraction_index, replicate, "
                "method_index]) -- deliberately NOT keyed by cell"
            ),
            "finite_difference_scheme": self.finite_difference_scheme,
            "epsilon": float(self.epsilon),
            "jacobian_root_tolerance": float(self.jacobian_root_tolerance),
            "nonlinear_root_tolerance": float(self.nonlinear_root_tolerance),
            "solver_tolerance": float(self.solver_tolerance),
            "solver_relax": float(self.solver_relax),
            "nonlinear_magnitude_upper_bound_multiple_of_total_demand": float(
                self.max_magnitude_multiple
            ),
            "nonlinear_tie_tolerance": float(self.nonlinear_tie_tolerance),
            "hydraulic_acceptability_criterion": (
                "continuity residual < 1e-9 of total consumer demand. The production criterion "
                "(residual < 1e-3 m3/s absolute) detects none of the 48 failed solves found in a "
                "79,332-solve dense sweep, because 1e-3 m3/s is 1.1-2.1x this network's total "
                "demand; the raw MINPACK flag detects all of them but is false on 29.6% of solves "
                "whose residual is ~1e-16. HydraulicSolver.converged is untouched."
            ),
            "column_scaling": self.column_scaling,
            "solver_variant": self.solver_variant,
            "ridge_alpha_relative": float(self.ridge_alpha_relative),
            "lasso_alpha": float(self.lasso_alpha),
            "hyperparameter_provenance": (
                "frozen: selected on the design partition of the point-versus-set benchmark and "
                "reused verbatim. No selection of any kind happens in this phase."
            ),
        }


# --- deterministic keys --------------------------------------------------------


def state_seed(state_id: str, salt: int = 0) -> int:
    """Process-stable per-state seed.

    Byte-identical to the frozen runner's derivation. ``hash()`` on a ``str`` is
    salted per interpreter process, which would make a parallel run irreproducible
    while looking deterministic inside any single worker.
    """
    digest = zlib.crc32(str(state_id).encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


def fraction_index(config: MatrixConfig, magnitude_fraction: float) -> int:
    """Position of a magnitude fraction in the design, used as an RNG key part.

    An index rather than the float itself, because a float would have to be
    quantised to enter a seed sequence and any quantisation rule is one more
    thing that could differ between a run and its reproduction.
    """
    for index, fraction in enumerate(config.magnitude_fractions):
        if float(fraction) == float(magnitude_fraction):
            return index
    raise ValueError(f"magnitude fraction {magnitude_fraction!r} is not in the design")


def replicate_key(replicate: int) -> int:
    """Non-negative RNG-key form of a replicate index.

    ``SeedSequence`` accepts non-negative integers only, and ``CLEAN_REPLICATE``
    is ``-1`` so that a noise-free row can never be mistaken for replicate 0 in a
    table. Shifting by one keeps the two spaces disjoint in the key as well: the
    clean rows key on 0 and replicate ``r`` keys on ``r + 1``.
    """
    key = int(replicate) + 1
    if key < 0:
        raise ValueError(f"replicate {replicate!r} is below CLEAN_REPLICATE")
    return key


def noise_generator(
    config: MatrixConfig,
    state_id: str,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
) -> np.random.Generator:
    """Measurement-noise stream for one case, identical across every cell.

    The cell id is deliberately absent from the key. Two noisy cells that differ
    only in their forward or inverse model must see the *same* ``epsilon_noise``,
    or the paired difference between them measures the random draw as well as the
    modelling change, and no amount of replication removes that.
    """
    return np.random.default_rng(
        [
            int(config.study_seed),
            state_seed(state_id),
            int(true_node),
            fraction_index(config, magnitude_fraction),
            replicate_key(replicate),
        ]
    )


def measurement_noise(
    config: MatrixConfig,
    state_id: str,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
    n_sensors: int,
) -> np.ndarray:
    """The additive sensor-noise vector for one case."""
    rng = noise_generator(config, state_id, true_node, magnitude_fraction, replicate)
    return rng.normal(0.0, float(config.noise_sd), int(n_sensors))


def tie_generator(
    config: MatrixConfig,
    state_id: str,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
    method: str,
) -> np.random.Generator:
    """Tie-break stream for one (case, estimator), identical across every cell.

    Keyed by the estimator because the estimators are separate objects whose ties
    are unrelated, and *not* keyed by the cell for exactly the reason the noise
    stream is not: an estimator facing the same tie in two cells must break it the
    same way, or a cell-to-cell difference partly measures a coin toss.
    """
    if method not in METHOD_INDEX:
        raise ValueError(f"unknown method {method!r}; add it to METHOD_ORDER first")
    return np.random.default_rng(
        [
            int(config.tiebreak_seed),
            state_seed(state_id),
            int(true_node),
            fraction_index(config, magnitude_fraction),
            replicate_key(replicate),
            int(METHOD_INDEX[method]),
        ]
    )


# --- hydraulic states ----------------------------------------------------------


@dataclass
class StateContext:
    """One hydraulic operating state: its parameters, its ``A``, and its prober.

    Exposes ``candidates``, ``fold`` and ``hop`` so that Phase 2B's validated
    :func:`estimator_validation.localisation_readout` can be called on it
    directly rather than reimplemented -- the readout reads exactly those three
    attributes, and reusing it keeps one definition of "degeneracy-aware".
    """

    state_id: str
    partition: str
    demand_period: str
    demand_multiplier: float
    demands: np.ndarray
    network: object
    sensors: list[int]
    candidates: list[int]
    A: np.ndarray
    total_demand: float
    fold: dict[int, int]
    classes: list[list[int]]
    hop: np.ndarray
    config: MatrixConfig
    probe: object = None
    diagnostics: dict = field(default_factory=dict)
    position: dict[int, int] = field(init=False)

    def __post_init__(self) -> None:
        self.position = {int(node): index for index, node in enumerate(self.candidates)}

    @property
    def A_S(self) -> np.ndarray:
        return self.A[:, self.candidates]

    @property
    def n_sensors(self) -> int:
        return len(self.sensors)

    @property
    def max_magnitude(self) -> float:
        return float(self.config.max_magnitude_multiple) * float(self.total_demand)

    def magnitude(self, fraction: float) -> float:
        return float(fraction) * float(self.total_demand)


def make_validated_probe(solver, demands: np.ndarray, sensor_nodes: list[int]):
    """A :class:`HydraulicProbe` whose baseline is judged on its residual.

    ``HydraulicProbe.__post_init__`` refuses to build if the baseline solve's
    ``converged`` flag is false, and that flag is ``result.success and residual <
    tolerance``. At ``root_tolerance = 1e-14`` MINPACK's ``hybr`` routinely
    returns "xtol is too small, no further improvement is possible" and therefore
    ``success = False`` on solves whose continuity residual is ``2e-17``, which
    Phase 3 documented and this study's rules say explicitly must not be treated
    as a failure.

    Measured on the locked state design: **7 of 24 states** raise on the flag at
    the validated tolerance, with baseline residuals from ``2.1e-17`` to
    ``4.1e-16`` -- in every case *smaller* than the residual the same state
    reports while being called converged at ``1e-9`` (``1.4e-15`` to
    ``2.7e-10``). The flag is pessimistic, not informative, and dropping those
    states would remove the best-converged third of the design for a reason that
    has nothing to do with the physics.

    Both readings are kept on the returned probe. ``HydraulicSolver.converged``
    itself is untouched: the production semantics are unchanged and this is a
    validation-level acceptance criterion applied by this study only.
    """
    from research_pipeline import model_validation as mv

    baseline = solver.solve(np.asarray(demands, dtype=float), leaks=None)
    residual = float(baseline.get("residual", np.nan))
    tolerance = float(getattr(solver, "tolerance", 1e-3))
    if not (residual < tolerance):
        raise RuntimeError(
            f"baseline hydraulic solve residual {residual:.3e} is outside the solver "
            f"tolerance {tolerance:.1e}"
        )

    probe = mv.HydraulicProbe.__new__(mv.HydraulicProbe)
    probe.solver = solver
    probe.demands = np.asarray(demands, dtype=float)
    probe.sensor_nodes = [int(node) for node in sensor_nodes]
    probe.baseline_heads = np.asarray(baseline["heads"], dtype=float)
    probe.baseline_record = baseline
    return probe, {
        "baseline_flag_converged": bool(baseline.get("converged", False)),
        "baseline_residual": residual,
        "baseline_solver_message": str(baseline.get("message", "")),
        "baseline_accepted_by_residual": True,
    }


def jacobian_diagnostics(
    probe, epsilon: float, A: np.ndarray, continuity_scale: float
) -> dict:
    """Re-measure the finite-difference solves behind ``A`` and check they match.

    ``build_jacobian`` returns columns without reporting how well each perturbed
    solve converged, so a column assembled from a bad solve would be invisible.
    Every column is therefore recomputed here through the same public probe call
    and compared bitwise -- which both verifies the construction is deterministic
    and lets the per-solve residual travel into the manifest instead of being
    discarded. Forty-five extra solves cost about 40 ms per state.

    The verdict is the *relative* continuity residual, for the same reason it is
    everywhere else in this phase: the absolute ``1e-3 m^3/s`` tolerance exceeds
    this network's total consumer demand and cannot fail. Measured across the 25
    states, 24 of them have a worst column at ``1.4e-13`` to ``3.2e-12`` of total
    demand, and one -- ``locked_test_01`` -- has a single column at ``5.4e-4``.
    A contaminated column is not a cosmetic problem: it is how Phase 2A's false
    separability arises, so the offending column ids are named rather than counted.
    """
    residuals: list[float] = []
    flag_failures = 0
    max_column_difference = 0.0
    unacceptable: list[int] = []
    scale = float(continuity_scale) if continuity_scale else 1.0
    for node in range(probe.solver.num_nodes):
        difference, solution = probe.full_heads(node, float(epsilon))
        residual = float(solution.get("residual", np.nan))
        residuals.append(residual)
        if not solution.get("converged", False):
            flag_failures += 1
        if not (residual / scale < RELATIVE_CONTINUITY_TOLERANCE):
            unacceptable.append(int(node))
        column = difference[probe.sensor_nodes] / float(epsilon)
        max_column_difference = max(
            max_column_difference, float(np.max(np.abs(column - np.asarray(A)[:, node])))
        )
    tolerance = float(getattr(probe.solver, "tolerance", 1e-3))
    return {
        "jacobian_max_continuity_residual": float(np.max(residuals)),
        "jacobian_max_relative_continuity": float(np.max(residuals) / scale),
        "jacobian_n_solves_over_tolerance": int(sum(1 for r in residuals if not (r < tolerance))),
        "jacobian_n_unacceptable_columns": len(unacceptable),
        "jacobian_unacceptable_columns": ",".join(str(node) for node in unacceptable),
        "jacobian_n_flag_failures": int(flag_failures),
        "jacobian_n_solves": int(len(residuals)),
        "jacobian_recomputation_max_abs_difference": max_column_difference,
        "structural_twin_max_relative_gap": structural_twin_gap(A, probe.sensor_nodes),
    }


def structural_twin_gap(A: np.ndarray, sensor_nodes: list[int]) -> float:
    """Largest relative gap between columns that should be exactly identical.

    Structural equivalence is a topological property, so the columns of a class
    must agree to the solver's arithmetic noise. Phase 2A measured that gap at
    ``1.5e-13`` at the validated tolerance and identified ``2.5e-8`` -- produced
    by the production tolerance -- as the defect that let the clean linear cell
    score above the structural ceiling. This is therefore the single number that
    says whether a state's Jacobian carries false separability, and it is computed
    from the classes hard-coded below because the graph is not available here.
    """
    classes = ([1, 5], [3, 8], [7, 9], [12, 16], [19, 22, 27], [43, 44])
    A = np.asarray(A, dtype=float)
    worst = 0.0
    for members in classes:
        if max(members) >= A.shape[1]:
            continue
        reference = A[:, members[0]]
        scale = float(np.linalg.norm(reference))
        if scale <= 0.0:
            continue
        for other in members[1:]:
            worst = max(worst, float(np.linalg.norm(A[:, other] - reference) / scale))
    return worst


def _state_network(base_network, demands: np.ndarray):
    """A ``WaterNetwork`` on the base pipe parameters carrying ``demands``."""
    from core.network import WaterNetwork

    return WaterNetwork(
        np.array(base_network.nodes, copy=True),
        np.array(base_network.edges, copy=True),
        np.array(demands, dtype=float, copy=True),
        {
            "roughness": np.array(base_network.params["roughness"], copy=True),
            "diameter": np.array(base_network.params["diameter"], copy=True),
            "length": np.array(base_network.params["length"], copy=True),
        },
    )


def build_state_context(
    base_network,
    sensors: list[int],
    candidates: list[int],
    graph: nx.Graph,
    state_id: str,
    demands: np.ndarray,
    config: MatrixConfig,
    partition: str = "base",
    demand_period: str = "base",
    demand_multiplier: float = 1.0,
) -> StateContext:
    """Build the probe and the validated Jacobian for one state.

    One ``WaterNetwork`` and one ``HydraulicSolver`` serve both roles: ``A`` is
    the finite-difference Jacobian of *this* probe, and the nonlinear
    observations are drawn from the *same* probe. That is what makes parameter
    mismatch structurally absent rather than merely disabled -- there is no
    second parameter array for a mismatch to exist between.

    The Jacobian is rebuilt here at ``root_tolerance = 1e-14`` rather than taken
    from the state generator, whose ``build_sensitivity`` uses the production
    ``1e-9``. Phase 2A showed the difference is not cosmetic: at ``1e-9``
    structurally identical columns differ by ``2.5e-8`` relative and the clean
    linear cell then scores *above* the structural ceiling.
    """
    from core.solver import HydraulicSolver

    from research_pipeline import model_validation as mv

    network = _state_network(base_network, demands)
    solver = HydraulicSolver(
        network,
        tolerance=float(config.solver_tolerance),
        relax=float(config.solver_relax),
        root_tolerance=float(config.jacobian_root_tolerance),
    )
    probe, baseline = make_validated_probe(solver, network.demands, sensors)
    A = mv.build_jacobian(probe, float(config.epsilon), scheme=str(config.finite_difference_scheme))
    total_demand = float(np.sum(np.asarray(network.demands, dtype=float)[1:]))
    diagnostics = {
        **baseline,
        **jacobian_diagnostics(probe, float(config.epsilon), A, total_demand),
    }

    representative = mv.structural_equivalence_classes(graph, sensors, source_node=0)
    classes = mv.classes_from_representatives(representative, list(candidates))
    fold = mv.representative_lookup(classes)

    return StateContext(
        state_id=str(state_id),
        partition=str(partition),
        demand_period=str(demand_period),
        demand_multiplier=float(demand_multiplier),
        demands=np.asarray(network.demands, dtype=float),
        network=network,
        sensors=[int(node) for node in sensors],
        candidates=[int(node) for node in candidates],
        A=np.asarray(A, dtype=float),
        total_demand=float(np.sum(np.asarray(network.demands, dtype=float)[1:])),
        fold=fold,
        classes=classes,
        hop=ev.hop_distance_matrix(graph, [int(node) for node in candidates]),
        config=config,
        probe=probe,
        diagnostics=diagnostics,
    )


def mismatch_assertion(state: StateContext, source_state=None) -> dict:
    """Assert, and record, that truth and inverse parameters are identical.

    Two independent statements are made. The structural one is that this state's
    ``A`` and its nonlinear observations come from the same ``WaterNetwork``
    object, so no second parameter set exists. The element-wise one applies when
    the state came from the pilot state generator: its ``truth`` and ``nominal``
    parameter arrays are compared field by field, which is the check that would
    catch a mismatch fraction accidentally left non-zero.

    Raises rather than returns on failure. A mismatch inside the core matrix
    would silently convert every "linearisation" measurement into "linearisation
    plus an uncontrolled parameter perturbation", which is precisely the confound
    this design exists to remove.
    """
    record: dict = {
        "state_id": state.state_id,
        "single_parameter_object": True,
        "jacobian_and_observation_network_identical": bool(
            getattr(state.probe.solver, "network", state.network) is state.network
        ),
        "roughness_mismatch_relative_sd": 0.0,
        "diameter_mismatch_relative_sd": 0.0,
        "demand_mismatch_relative_sd": 0.0,
        "elementwise_checked": False,
    }
    if not record["jacobian_and_observation_network_identical"]:
        raise AssertionError(
            f"state {state.state_id}: the probe's solver is not on this state's network"
        )
    if source_state is not None:
        for name in ("roughness", "diameter", "length", "demands"):
            nominal = np.asarray(getattr(source_state.nominal, name), dtype=float)
            truth = np.asarray(getattr(source_state.truth, name), dtype=float)
            if not np.array_equal(nominal, truth):
                raise AssertionError(
                    f"state {state.state_id}: truth.{name} differs from nominal.{name}; "
                    "parameter mismatch is not disabled"
                )
        if bool(getattr(source_state, "is_model_mismatch", False)):
            raise AssertionError(f"state {state.state_id} is flagged is_model_mismatch")
        if not np.array_equal(
            np.asarray(source_state.nominal.demands, dtype=float), state.demands
        ):
            raise AssertionError(
                f"state {state.state_id}: the probe's demands are not the state's nominal demands"
            )
        record["elementwise_checked"] = True
        record["max_abs_truth_minus_nominal"] = 0.0
        record["is_model_mismatch_flag"] = False
    return record


# --- observation generation ----------------------------------------------------


def generate_clean_observations(
    state: StateContext, true_node: int, magnitude: float
) -> dict[str, np.ndarray]:
    """Both clean observations for one leak case, generated once.

    ``linear`` is ``q a_j``, the exact matched-linear observation Phase 2B's
    ``LL0`` used. ``nonlinear`` is ``h(with leak) - h(no leak)`` at the sensors
    under the full hydraulic model, the convention Phase 2A fixed and Phase 3
    used. Both are returned together so that every cell of a case is guaranteed
    to describe the same leak, at the same magnitude, in the same state.

    The generating solve is judged on the relative continuity criterion, not on
    the solver's flag or its absolute residual, for the reasons set out in
    ``nonlinear_estimation.RELATIVE_CONTINUITY_TOLERANCE``. Measured over the
    dense sweep, no study magnitude in any state produces an unacceptable solve,
    so this check is expected never to fire -- which is exactly why it is worth
    having: a corrupted *observation* would contaminate four cells at once and
    would be indistinguishable from an estimator failure downstream.
    """
    from research_pipeline import nonlinear_estimation as nle

    index = state.position[int(true_node)]
    difference, solution = state.probe.full_heads(int(true_node), float(magnitude))
    residual = float(solution.get("residual", np.nan))
    relative = residual / state.total_demand if state.total_demand > 0 else np.inf
    if not (relative < nle.RELATIVE_CONTINUITY_TOLERANCE):
        raise RuntimeError(
            f"state {state.state_id}: the generating hydraulic solve for node {int(true_node)} "
            f"at q = {float(magnitude):.6e} has a continuity residual of {relative:.3e} of total "
            "consumer demand, above the validation criterion; the observation is not usable"
        )
    return {
        "linear": float(magnitude) * state.A_S[:, index],
        "nonlinear": np.asarray(difference[state.probe.sensor_nodes], dtype=float),
        "generation_relative_continuity": float(relative),
    }


def observation_for_cell(
    cell: CellSpec,
    clean: dict[str, np.ndarray],
    noise: np.ndarray | None,
) -> np.ndarray:
    """Assemble ``y`` for one cell from the shared clean observations and noise."""
    base = np.asarray(clean[cell.generation_model], dtype=float)  # 'linear' or 'nonlinear'

    if not cell.noise_enabled:
        return base
    if noise is None:
        raise ValueError(f"cell {cell.cell_id} is a noisy cell but no noise vector was supplied")
    return base + np.asarray(noise, dtype=float)


# --- margins -------------------------------------------------------------------


def score_margins(state: StateContext, scores: np.ndarray, winner_index: int) -> dict:
    """Separation between the winning score and the next candidate, two ways.

    ``raw`` is the plain second-best. ``distinguishable`` excludes every member
    of the winner's structural class, because a structural twin's score differs
    from the winner's only by arithmetic noise and a margin measured against it
    says nothing about confidence. Both are kept: the raw one is what a naive
    reading of the score vector would report, and the gap between the two is
    itself informative.
    """
    scores = np.asarray(scores, dtype=float)
    best = float(scores[int(winner_index)])
    others = np.delete(scores, int(winner_index))
    raw = float(best - np.max(others)) if others.size else float("nan")

    winner_node = int(state.candidates[int(winner_index)])
    outside = np.array(
        [state.fold[int(node)] != state.fold[winner_node] for node in state.candidates], dtype=bool
    )
    distinguishable = float(best - np.max(scores[outside])) if outside.any() else float("nan")
    return {
        "margin_raw": raw,
        "margin_to_distinguishable": distinguishable,
        "n_in_winner_structural_class": int(np.count_nonzero(~outside)),
    }


# --- the central per-cell entry point ------------------------------------------


def run_point_estimation_cell(
    generation_model: str,
    inversion_model: str,
    noise_enabled: bool,
    state: StateContext,
    leak_node: int,
    magnitude_fraction: float,
    replicate: int,
    config: MatrixConfig,
    clean: dict[str, np.ndarray] | None = None,
    noise: np.ndarray | None = None,
    taxonomy: pd.DataFrame | None = None,
) -> list[dict]:
    """Run one cell of the matrix on one leak case and return its raw result rows.

    This is the only place a cell's semantics are defined. Everything else in the
    phase -- the runner, the tests, the compatibility arms -- goes through it, so
    that there is exactly one implementation of "what ``NLN`` means" and no cell
    can drift from its definition by being special-cased somewhere.

    Returns one row per estimator: one per linear method for a linear-inversion
    cell, exactly one for a nonlinear-inversion cell.
    """
    cell = resolve_cell(generation_model, inversion_model, noise_enabled)
    magnitude = state.magnitude(magnitude_fraction)
    if clean is None:
        clean = generate_clean_observations(state, int(leak_node), magnitude)
    if cell.noise_enabled and noise is None:
        noise = measurement_noise(
            config,
            state.state_id,
            int(leak_node),
            magnitude_fraction,
            int(replicate),
            state.n_sensors,
        )
    y = observation_for_cell(cell, clean, noise)

    common = _case_identity(
        state, cell, int(leak_node), magnitude_fraction, magnitude, int(replicate), taxonomy
    )
    if cell.inversion_model == "linear":
        return _invert_linear(
            state, y, magnitude, int(leak_node), magnitude_fraction, int(replicate), config, common
        )
    return _invert_nonlinear(
        state, y, magnitude, int(leak_node), magnitude_fraction, int(replicate), config, common
    )


def resolve_cell(generation_model: str, inversion_model: str, noise_enabled: bool) -> CellSpec:
    """The unique cell with these three factor levels."""
    for cell in CELLS:
        if (
            cell.generation_model == generation_model
            and cell.inversion_model == inversion_model
            and bool(cell.noise_enabled) == bool(noise_enabled)
        ):
            return cell
    raise ValueError(
        f"no cell for generation={generation_model!r} inversion={inversion_model!r} "
        f"noise={noise_enabled!r}"
    )


def _case_identity(
    state: StateContext,
    cell: CellSpec,
    true_node: int,
    magnitude_fraction: float,
    magnitude: float,
    replicate: int,
    taxonomy: pd.DataFrame | None,
) -> dict:
    """Identity and candidate-class columns carried on every raw row."""
    tier = "unknown"
    noise_equivalent = False
    if taxonomy is not None:
        row = taxonomy.loc[taxonomy["node"] == int(true_node)]
        if len(row):
            tier = str(row["identifiability_tier"].iloc[0])
            noise_equivalent = bool(row["is_noise_equivalent"].iloc[0])
    members = [
        int(node)
        for node in state.candidates
        if state.fold[int(node)] == state.fold[int(true_node)]
    ]
    return {
        "cell_id": cell.cell_id,
        "generation_model": cell.generation_model,
        "inversion_model": cell.inversion_model,
        "noise_enabled": bool(cell.noise_enabled),
        "state_id": state.state_id,
        "state_partition": state.partition,
        "demand_period": state.demand_period,
        "true_node": int(true_node),
        "magnitude_fraction": float(magnitude_fraction),
        "true_magnitude_m3s": float(magnitude),
        "replicate": int(replicate),
        "candidate_tier": tier,
        "true_node_is_noise_equivalent": noise_equivalent,
        "structural_class_id": int(state.fold[int(true_node)]),
        "structural_class_size": len(members),
        "structural_class_members": ",".join(str(node) for node in members),
        "is_structural_singleton": len(members) == 1,
    }


def _invert_linear(
    state: StateContext,
    y: np.ndarray,
    magnitude: float,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
    config: MatrixConfig,
    common: dict,
) -> list[dict]:
    """Score one observation with every linear estimator, via the shipped routes."""
    from research_pipeline import point_set_estimation as pse

    A_S = state.A_S
    true_index = state.position[int(true_node)]
    score_config = config.score_config()
    rows: list[dict] = []

    for method in config.linear_methods:
        scores, diagnostics = pse.score_vectors_with_diagnostics(
            method,
            A_S,
            np.atleast_2d(y),
            score_config,
            magnitudes=np.array([float(magnitude)]) if method == "oracle_ml" else None,
        )
        vector = np.asarray(scores, dtype=float)[0]
        rng = tie_generator(
            config, state.state_id, true_node, magnitude_fraction, replicate, method
        )
        readout = ev.localisation_readout(state, vector, true_index, rng)
        winner = state.position[int(readout["predicted_node"])]
        peak = float(np.max(vector))
        rows.append(
            {
                **common,
                "method": method,
                "method_label": METHOD_LABELS[method],
                "column_scaling": config.column_scaling,
                "solver_variant": config.solver_variant,
                **readout,
                **score_margins(state, vector, winner),
                "observation_norm": float(np.linalg.norm(y)),
                "q_hat_predicted": _linear_magnitude_estimate(method, A_S, y, vector, winner),
                "q_hat_at_upper_bound": False,
                "n_solver_fallback_or_unconverged": int(diagnostics["n_fallback_or_unconverged"]),
                "n_solver_fallback": int(diagnostics["n_fallback"]),
                "n_solver_unconverged": int(diagnostics["n_unconverged"]),
                # LASSO only: rows where sklearn's LARS warm start raised and the
                # active-set refinement started from an empty support instead.
                "n_warm_start_failures": int(diagnostics.get("n_warm_start_failures", 0)),
                "max_kkt_violation": float(diagnostics["max_kkt_violation"]),
                "support_size": int(
                    np.count_nonzero(
                        vector
                        > ev.SUPPORT_RELATIVE_TOLERANCE * max(peak, np.finfo(float).tiny)
                    )
                ),
                "solver_route": str(diagnostics["solver"]),
            }
        )
    return rows


def _linear_magnitude_estimate(
    method: str, A_S: np.ndarray, y: np.ndarray, scores: np.ndarray, winner: int
) -> float:
    """The magnitude the estimator implies at its own predicted node.

    For the coefficient estimators the score *is* the unscaled coefficient, so the
    magnitude is read straight off it. ``nearest_signature`` scores a squared
    projection rather than an amplitude, so its implied magnitude is the
    closed-form profile optimum ``max(a_j'y, 0)/||a_j||^2`` its score is derived
    from -- the same quantity the nonlinear estimator fits numerically, which is
    what makes the two magnitudes comparable. The oracle is *handed* the
    magnitude and therefore estimates nothing.
    """
    if method in {"nnls_bvls", "ridge", "lasso"}:
        return float(scores[int(winner)])
    if method == "nearest_signature":
        column = np.asarray(A_S, dtype=float)[:, int(winner)]
        energy = float(column @ column)
        if energy <= 0.0:
            return float("nan")
        return float(max(float(column @ np.asarray(y, dtype=float)), 0.0) / energy)
    return float("nan")


def _invert_nonlinear(
    state: StateContext,
    y: np.ndarray,
    magnitude: float,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
    config: MatrixConfig,
    common: dict,
) -> list[dict]:
    """Invert one observation with the Phase 3 exhaustive nonlinear estimator."""
    from research_pipeline import nonlinear_estimation as nle

    true_index = state.position[int(true_node)]
    estimate = nle.exhaustive_nonlinear_estimate(
        state.probe,
        state.candidates,
        y,
        A_S=state.A_S,
        max_magnitude=state.max_magnitude,
        tie_tolerance=float(config.nonlinear_tie_tolerance),
        continuity_scale=state.total_demand,
    )
    rng = tie_generator(
        config, state.state_id, true_node, magnitude_fraction, replicate, NONLINEAR_METHOD
    )
    predicted_node, tie_nodes = nle.seeded_prediction(estimate, rng)
    winner = state.position[int(predicted_node)]

    true_rank = int(np.flatnonzero(estimate.order == true_index)[0]) + 1
    predicted_fit = estimate.fits[winner]
    true_fit = estimate.fits[true_index]
    objectives = estimate.relative_residuals
    best = float(objectives[winner])
    others = np.delete(objectives, winner)
    argmin_node = int(state.candidates[int(np.argmin(objectives))])

    bound = state.max_magnitude
    n_at_bound = int(sum(1 for fit in estimate.fits if fit.q_hat >= bound * (1.0 - 1e-9)))

    return [
        {
            **common,
            "method": NONLINEAR_METHOD,
            "method_label": METHOD_LABELS[NONLINEAR_METHOD],
            "column_scaling": "not applicable",
            "solver_variant": "phase3_exhaustive",
            "predicted_node": int(predicted_node),
            "predicted_node_argmax": argmin_node,
            "exact_correct": bool(int(predicted_node) == int(true_node)),
            "exact_correct_argmax": bool(argmin_node == int(true_node)),
            "degeneracy_aware_correct": bool(
                state.fold[int(predicted_node)] == state.fold[int(true_node)]
            ),
            "degeneracy_aware_correct_argmax": bool(
                state.fold[argmin_node] == state.fold[int(true_node)]
            ),
            "true_node_rank": true_rank,
            "true_node_score": float(true_fit.relative_residual),
            "max_score": float(np.max(objectives)),
            "graph_distance_error": float(state.hop[true_index, winner]),
            "n_exact_ties_at_top": int(np.count_nonzero(objectives == best)),
            "n_near_ties_at_top": int(estimate.tie_set.size),
            "tie_set_nodes": ",".join(str(int(node)) for node in tie_nodes),
            "tie_set_size": int(tie_nodes.size),
            "true_node_in_tie_set": bool(int(true_node) in {int(n) for n in tie_nodes}),
            "tie_set_is_union_of_classes": bool(
                nle.tie_block_respects_classes(estimate.tie_set, state.candidates, state.fold)
            ),
            # Minimisation objective: the margin is second-best minus best, and the
            # "distinguishable" form is Phase 3's gap to the next tie block, which
            # is by construction outside the winner's structural class.
            "margin_raw": float(np.min(others) - best) if others.size else float("nan"),
            "margin_to_distinguishable": float(estimate.margin_to_next_distinguishable()),
            "n_in_winner_structural_class": int(
                sum(
                    1
                    for node in state.candidates
                    if state.fold[int(node)] == state.fold[int(predicted_node)]
                )
            ),
            "observation_norm": float(estimate.observation_norm),
            "best_relative_residual": float(estimate.best_relative_residual),
            "true_node_relative_residual": float(true_fit.relative_residual),
            "q_hat_predicted": float(predicted_fit.q_hat),
            "q_hat_true_node": float(true_fit.q_hat),
            "q_hat_at_upper_bound": bool(predicted_fit.q_hat >= bound * (1.0 - 1e-9)),
            "n_fits_at_upper_bound": n_at_bound,
            "nonlinear_magnitude_upper_bound_m3s": float(bound),
            "support_size": 1,
            "solver_route": "exhaustive per-candidate bounded least_squares over the hydraulic model",
            # Hydraulic diagnostics, kept apart per the study rules: the raw
            # MINPACK flag is pessimistic at root_tolerance = 1e-14 and is not by
            # itself a verdict on the solve.
            "n_hydraulic_flag_failures": estimate.total_hydraulic_flag_failures(),
            "n_hydraulic_residual_failures": estimate.total_hydraulic_residual_failures(),
            "n_hydraulic_relative_failures": estimate.total_hydraulic_relative_failures(),
            "max_hydraulic_continuity_residual": estimate.max_hydraulic_residual(),
            "max_relative_continuity": estimate.max_relative_continuity(),
            "n_refits_attempted": estimate.total_refits_attempted(),
            "n_refits_kept": estimate.total_refits_kept(),
            "n_unacceptable_fits": estimate.n_unacceptable_fits(),
            "final_hydraulic_residual_predicted": float(predicted_fit.final_hydraulic_residual),
            "final_solve_converged_by_residual": bool(
                predicted_fit.final_solve_converged_by_residual
            ),
            # The verdict that matters. The absolute criterion above reports zero
            # failures on solves that are 1.5% wrong on mass balance, because the
            # 1e-3 m^3/s tolerance exceeds this network's entire throughput.
            "hydraulically_acceptable": bool(estimate.n_unacceptable_fits() == 0),
            "predicted_fit_hydraulically_acceptable": bool(
                predicted_fit.hydraulically_acceptable
            ),
            "true_node_fit_hydraulically_acceptable": bool(
                true_fit.hydraulically_acceptable
            ),
            "n_optimiser_non_convergences": int(
                sum(1 for fit in estimate.fits if not fit.converged)
            ),
            "n_hydraulic_evaluations": estimate.total_function_evaluations(),
            # Fits the trust-region solve could not finish, answered by the
            # bounded fallback instead. Nonzero only in the noisy cells, where
            # a_j'y can go negative; see nonlinear_estimation.BOUNDED_FALLBACK_STATUS.
            "n_bounded_fallbacks": estimate.total_bounded_fallbacks(),
            "n_solver_fallback_or_unconverged": 0,
            "n_solver_fallback": 0,
            "n_solver_unconverged": 0,
            "n_warm_start_failures": 0,
            "max_kkt_violation": float("nan"),
        }
    ]


# --- one full case, all applicable cells ---------------------------------------


def run_case(
    state: StateContext,
    true_node: int,
    magnitude_fraction: float,
    replicate: int,
    config: MatrixConfig,
    taxonomy: pd.DataFrame | None = None,
    cells: tuple[CellSpec, ...] | None = None,
) -> list[dict]:
    """Every applicable cell for one ``(state, node, magnitude, replicate)`` case.

    Clean observations and the noise vector are built once and shared, which is
    the mechanism that *delivers* the "same hydraulic cases" and "same noise
    realisation" controls rather than merely asserting them afterwards.

    ``replicate == CLEAN_REPLICATE`` selects the four noise-free cells; any
    non-negative replicate selects the four noisy ones.
    """
    cells = cells if cells is not None else config.cells()
    noisy = int(replicate) != CLEAN_REPLICATE
    selected = [cell for cell in cells if bool(cell.noise_enabled) == noisy]
    if not selected:
        return []

    magnitude = state.magnitude(magnitude_fraction)
    clean = generate_clean_observations(state, int(true_node), magnitude)
    noise = (
        measurement_noise(
            config,
            state.state_id,
            int(true_node),
            magnitude_fraction,
            int(replicate),
            state.n_sensors,
        )
        if noisy
        else None
    )

    rows: list[dict] = []
    for cell in selected:
        rows.extend(
            run_point_estimation_cell(
                cell.generation_model,
                cell.inversion_model,
                cell.noise_enabled,
                state,
                int(true_node),
                float(magnitude_fraction),
                int(replicate),
                config,
                clean=clean,
                noise=noise,
                taxonomy=taxonomy,
            )
        )
    return rows


# --- aggregation ---------------------------------------------------------------

#: ``k`` values at which candidate-set coverage is reported.
COVERAGE_K: tuple[int, ...] = (1, 2, 3, 5, 10, 20)


def _fraction(series: pd.Series) -> float:
    return float(series.mean()) if len(series) else float("nan")


def summarise_group(frame: pd.DataFrame) -> dict:
    """Every metric of section 15, computed from one block of raw rows.

    Raw and degeneracy-aware accuracy are reported side by side always. The raw
    number is bounded above by the structural ceiling ``37/44 = 0.8409`` and a
    reader who sees only it will read the ceiling as a failure; the
    degeneracy-aware number folds each prediction onto its structural class and
    is the one that can reach 1.0. Neither replaces the other.
    """
    singleton = frame[frame["is_structural_singleton"]]
    structural = frame[frame["candidate_tier"] == "structural_equivalent"]
    noise_equivalent = frame[frame["candidate_tier"] == "noise_equivalent"]
    separable = frame[frame["candidate_tier"] == "separable"]
    distance = frame["graph_distance_error"].astype(float)
    rank = frame["true_node_rank"].astype(float)

    summary = {
        "n_cases": int(len(frame)),
        "raw_exact_accuracy": _fraction(frame["exact_correct"]),
        "degeneracy_aware_accuracy": _fraction(frame["degeneracy_aware_correct"]),
        "singleton_conditioned_accuracy": _fraction(singleton["exact_correct"]),
        "structural_conditioned_accuracy": _fraction(structural["exact_correct"]),
        "noise_equivalent_conditioned_accuracy": _fraction(noise_equivalent["exact_correct"]),
        "separable_conditioned_accuracy": _fraction(separable["exact_correct"]),
        "n_singleton_cases": int(len(singleton)),
        "n_structural_equivalent_cases": int(len(structural)),
        "n_noise_equivalent_cases": int(len(noise_equivalent)),
        "n_separable_cases": int(len(separable)),
        "within_1_hop_accuracy": float((distance <= 1.0).mean()) if len(frame) else float("nan"),
        "within_2_hop_accuracy": float((distance <= 2.0).mean()) if len(frame) else float("nan"),
        "mean_graph_distance": float(distance.mean()) if len(frame) else float("nan"),
        "median_graph_distance": float(distance.median()) if len(frame) else float("nan"),
        "p90_graph_distance": float(distance.quantile(0.90)) if len(frame) else float("nan"),
        "mean_true_node_rank": float(rank.mean()) if len(frame) else float("nan"),
        "median_true_node_rank": float(rank.median()) if len(frame) else float("nan"),
        "p90_true_node_rank": float(rank.quantile(0.90)) if len(frame) else float("nan"),
        "median_margin_to_distinguishable": float(
            pd.to_numeric(frame["margin_to_distinguishable"], errors="coerce").median()
        )
        if len(frame)
        else float("nan"),
        "mean_support_size": float(frame["support_size"].astype(float).mean())
        if len(frame)
        else float("nan"),
        "solver_fallback_or_unconverged_rate": float(
            frame["n_solver_fallback_or_unconverged"].astype(float).clip(upper=1.0).mean()
        )
        if len(frame)
        else float("nan"),
    }
    for k in COVERAGE_K:
        summary[f"top_{k}_recall"] = float((rank <= k).mean()) if len(frame) else float("nan")

    if "q_hat_predicted" in frame:
        estimated = frame[np.isfinite(pd.to_numeric(frame["q_hat_predicted"], errors="coerce"))]
        if len(estimated):
            q_hat = pd.to_numeric(estimated["q_hat_predicted"], errors="coerce").astype(float)
            q_true = estimated["true_magnitude_m3s"].astype(float)
            error = q_hat - q_true
            summary.update(
                {
                    "n_magnitude_cases": int(len(estimated)),
                    "magnitude_absolute_error_median": float(error.abs().median()),
                    "magnitude_absolute_error_max": float(error.abs().max()),
                    "magnitude_relative_error_median": float((error / q_true).abs().median()),
                    "magnitude_relative_error_max": float((error / q_true).abs().max()),
                    "magnitude_bias": float(error.mean()),
                    "magnitude_rmse": float(np.sqrt(float((error**2).mean()))),
                }
            )
    if "q_hat_at_upper_bound" in frame:
        summary["magnitude_at_upper_bound_rate"] = _fraction(frame["q_hat_at_upper_bound"])
    if "hydraulically_acceptable" in frame and frame["hydraulically_acceptable"].notna().any():
        # Linear-inversion rows have no hydraulic solve to judge, so they carry NaN
        # and are counted as acceptable rather than dragging the rate down.
        summary["hydraulically_acceptable_rate"] = float(
            frame["hydraulically_acceptable"].map(lambda v: True if pd.isna(v) else bool(v)).mean()
        )
    return summary


def summarise(frame: pd.DataFrame, by: tuple[str, ...] = ("cell_id", "method")) -> pd.DataFrame:
    """Aggregate raw rows into the metric table, grouped by ``by``."""
    rows: list[dict] = []
    for keys, group in frame.groupby(list(by), sort=False, dropna=False):
        keys = keys if isinstance(keys, tuple) else (keys,)
        rows.append({**dict(zip(by, keys)), **summarise_group(group)})
    ordering = {cell.cell_id: index for index, cell in enumerate(CELLS)}
    table = pd.DataFrame(rows)
    if "cell_id" in table:
        table = table.assign(_cell=table["cell_id"].map(ordering))
    if "method" in table:
        table = table.assign(_method=table["method"].map(METHOD_INDEX))
    sort_keys = [key for key in ("_cell", "_method") if key in table]
    if sort_keys:
        table = table.sort_values(sort_keys).drop(columns=sort_keys)
    return table.reset_index(drop=True)
