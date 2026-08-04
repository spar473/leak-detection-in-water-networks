"""Model-mismatch states for the sensor-placement rejection pilot.

A model-mismatch test state means exactly this:

1. Synthetic observations ``y`` are generated from *perturbed true* hydraulic
   parameters ``theta_true``.
2. The sensitivity matrix ``A`` and the inverse localisation use *only* the
   nominal design parameters ``theta_nominal``.
3. ``theta_true`` never reaches the inverse solver or the placement selection.

If ``A`` were rebuilt from the perturbed parameters and then handed to the
inverse method, the experiment would measure ordinary hydraulic-state variation,
not model mismatch. That distinction is enforced here in code rather than by
convention: the design path and the observation path take *different types*
(:class:`NominalParameters` and :class:`TruthParameters`), which are siblings
rather than a parent/child pair, so neither function will accept the other's
input and no ``theta`` object can be shared between them by accident. Every array
is defensively copied on construction, so the two paths cannot alias the same
underlying buffer either.

Perturbable parameters
----------------------
``roughness``, ``diameter``, and ``demands`` are perturbed. Source head is *not*,
and cannot be: this solver pins node 0's head to 0 as the reference and recovers
flows from head *differences*, so adding a constant to the source head leaves
every flow, every head difference, and therefore every leak residual
``y = h(leak) - h(baseline)`` exactly unchanged. A "source head perturbation"
would be a silent no-op here, so it is documented as structurally absent rather
than implemented as one.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

# Imported for its sys.path side effect, which puts forward-model-refined on the
# path; `core.*` imports below are deferred to call time for the same reason the
# rest of the research pipeline defers them.
from research_pipeline import common as _common  # noqa: F401


def _frozen_copy(values, name: str, expected_size: int | None = None) -> np.ndarray:
    array = np.array(values, dtype=float, copy=True)
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional; got shape {array.shape}")
    if expected_size is not None and array.size != expected_size:
        raise ValueError(f"{name} must have length {expected_size}; got {array.size}")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} contains non-finite values")
    array.setflags(write=False)
    return array


@dataclass(frozen=True)
class _HydraulicParameters:
    """Shared payload for the two mutually exclusive parameter roles."""

    roughness: np.ndarray
    diameter: np.ndarray
    length: np.ndarray
    demands: np.ndarray

    def __post_init__(self) -> None:
        num_edges = len(np.asarray(self.roughness))
        object.__setattr__(self, "roughness", _frozen_copy(self.roughness, "roughness", num_edges))
        object.__setattr__(self, "diameter", _frozen_copy(self.diameter, "diameter", num_edges))
        object.__setattr__(self, "length", _frozen_copy(self.length, "length", num_edges))
        object.__setattr__(self, "demands", _frozen_copy(self.demands, "demands"))
        for name in ("roughness", "diameter", "length"):
            if np.any(getattr(self, name) <= 0.0):
                raise ValueError(f"{name} must be strictly positive")

    def as_params(self) -> dict[str, np.ndarray]:
        return {
            "roughness": np.array(self.roughness, copy=True),
            "diameter": np.array(self.diameter, copy=True),
            "length": np.array(self.length, copy=True),
        }


@dataclass(frozen=True)
class NominalParameters(_HydraulicParameters):
    """``theta_nominal``: the design model. Accepted only by :func:`build_sensitivity`.

    This is the only parameter set the inverse side of the experiment may ever
    see. It is deliberately *not* a superclass or subclass of
    :class:`TruthParameters`.
    """


@dataclass(frozen=True)
class TruthParameters(_HydraulicParameters):
    """``theta_true``: the perturbed reality. Accepted only by :func:`simulate_observation`.

    Passing this into the design path is a hard :class:`TypeError`, because doing
    so would silently convert a model-mismatch experiment into a matched-model
    one.
    """


def nominal_parameters_from_network(network) -> NominalParameters:
    """Read ``theta_nominal`` straight off a loaded :class:`WaterNetwork`."""
    return NominalParameters(
        roughness=network.params["roughness"],
        diameter=network.params["diameter"],
        length=network.params["length"],
        demands=network.demands,
    )


def perturb_to_truth(
    nominal: NominalParameters,
    rng: np.random.Generator,
    roughness_relative_sd: float = 0.10,
    diameter_relative_sd: float = 0.05,
    demand_relative_sd: float = 0.15,
) -> TruthParameters:
    """Draw a ``theta_true`` by perturbing ``theta_nominal``.

    Perturbations are independent lognormal multipliers, which keeps every
    physical quantity strictly positive without the truncation bias a clipped
    normal would introduce. Demands are perturbed *per node*, so the perturbation
    changes the spatial demand pattern rather than only its total.
    """
    if not isinstance(nominal, NominalParameters):
        raise TypeError(f"perturb_to_truth expects NominalParameters; got {type(nominal).__name__}")

    def _lognormal_multiplier(size: int, relative_sd: float) -> np.ndarray:
        relative_sd = float(relative_sd)
        if relative_sd <= 0.0:
            return np.ones(size)
        sigma = np.sqrt(np.log1p(relative_sd**2))
        return rng.lognormal(mean=-0.5 * sigma**2, sigma=sigma, size=size)

    roughness = np.asarray(nominal.roughness) * _lognormal_multiplier(nominal.roughness.size, roughness_relative_sd)
    diameter = np.asarray(nominal.diameter) * _lognormal_multiplier(nominal.diameter.size, diameter_relative_sd)

    demands = np.asarray(nominal.demands, dtype=float).copy()
    consumer = np.ones(demands.size, dtype=bool)
    consumer[0] = False  # node 0 is the compensating source, not a metered demand
    demands[consumer] = demands[consumer] * _lognormal_multiplier(int(np.count_nonzero(consumer)), demand_relative_sd)
    demands[0] = -float(np.sum(demands[consumer]))

    return TruthParameters(roughness=roughness, diameter=diameter, length=nominal.length, demands=demands)


def scale_demands(parameters, multiplier: float):
    """Return the same parameter role with demands scaled by a scalar multiplier.

    Used to build low/medium/high demand periods. The role (nominal vs truth) is
    preserved, so this helper cannot be used to launder one into the other.
    """
    demands = np.asarray(parameters.demands, dtype=float) * float(multiplier)
    return replace(parameters, demands=demands)


def _network_with(network, parameters: _HydraulicParameters):
    """Build a WaterNetwork carrying the supplied parameter set."""
    from core.network import WaterNetwork

    return WaterNetwork(
        np.array(network.nodes, copy=True),
        np.array(network.edges, copy=True),
        np.array(parameters.demands, copy=True),
        parameters.as_params(),
    )


def build_sensitivity(
    network,
    parameters: NominalParameters,
    sensor_nodes: list[int] | None = None,
    epsilon: float = 1e-5,
    solver_tolerance: float = 1e-3,
) -> dict:
    """Design path: build ``A`` from ``theta_nominal`` only.

    Raises :class:`TypeError` if handed :class:`TruthParameters`. That guard is
    the operative safeguard of the whole model-mismatch definition.
    """
    if not isinstance(parameters, NominalParameters):
        raise TypeError(
            "build_sensitivity is the design path and accepts NominalParameters only; "
            f"got {type(parameters).__name__}. Building A from the perturbed truth would "
            "convert this into a matched-model experiment."
        )

    from core.sensitivity import SensitivityAnalyzer
    from core.solver import HydraulicSolver

    design_network = _network_with(network, parameters)
    solver = HydraulicSolver(design_network, tolerance=solver_tolerance, relax=0.4)
    baseline = solver.solve(design_network.demands, leaks=None)
    if not baseline.get("converged", False):
        raise RuntimeError("nominal baseline solve did not converge; cannot build the design sensitivity matrix")

    analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
    result = analyzer.compute_A(design_network.demands, sensor_nodes=sensor_nodes)
    return {
        "A": np.asarray(result["A"], dtype=float),
        "baseline_heads": np.asarray(result["baseline_heads"], dtype=float),
        "sensor_nodes": list(result["sensor_nodes"]),
        "failed_columns": list(result["failed_columns"]),
        "epsilon": float(epsilon),
    }


def simulate_observation(
    network,
    parameters: TruthParameters,
    leak_vector: np.ndarray,
    sensor_nodes: list[int] | None = None,
    solver_tolerance: float = 1e-3,
) -> dict:
    """Observation path: generate ``y`` from ``theta_true`` only.

    Returns the head residual ``y = h(leak) - h(baseline)`` under the true model,
    restricted to ``sensor_nodes`` or at every node when that is ``None``. The
    all-node form is what the pilot uses: one hydraulic solve per leak scenario is
    then shared across every candidate sensor layout by row slicing, instead of
    re-solving the network once per layout.

    Raises :class:`TypeError` if handed :class:`NominalParameters`, since
    generating observations from the design model would remove the mismatch the
    state exists to create.
    """
    if not isinstance(parameters, TruthParameters):
        raise TypeError(
            "simulate_observation is the observation path and accepts TruthParameters only; "
            f"got {type(parameters).__name__}. Generating y from the nominal model would "
            "erase the model mismatch this state is meant to introduce."
        )

    from core.solver import HydraulicSolver

    truth_network = _network_with(network, parameters)
    solver = HydraulicSolver(truth_network, tolerance=solver_tolerance, relax=0.4)

    baseline = solver.solve(truth_network.demands, leaks=None)
    leaked = solver.solve(truth_network.demands, leaks=np.asarray(leak_vector, dtype=float))
    converged = bool(baseline.get("converged", False) and leaked.get("converged", False))

    full_residual = np.asarray(leaked["heads"], dtype=float) - np.asarray(baseline["heads"], dtype=float)
    sensors = list(range(full_residual.size)) if sensor_nodes is None else [int(node) for node in sensor_nodes]
    return {
        "y": full_residual[sensors],
        "converged": converged,
        "baseline_residual": float(baseline.get("residual", np.nan)),
        "leaked_residual": float(leaked.get("residual", np.nan)),
        "sensor_nodes": sensors,
    }
