"""Partitioned hydraulic states for the sensor-placement rejection pilot.

Produces three disjoint partitions of independent hydraulic states:

===============  =====  ===================================================
Partition        Size   Used for
===============  =====  ===================================================
``design``           6  Building ``A^(q)``; every design-time objective is
                        averaged over all six.
``validation``       6  Hyperparameter selection (prior scale, tau, ...).
``locked_test``     12  Final evaluation only; touched once.
===============  =====  ===================================================

Each state carries its own independently drawn *spatial* demand pattern (not a
scalar rescale of one shared pattern) and one of three demand periods, so the
partitions span low, medium, and high loading rather than one operating point.

Half of the locked-test states are model-mismatch states, where observations come
from a perturbed ``theta_true`` while the design matrix stays on
``theta_nominal``; the other half are matched, so the two can be contrasted. See
``research_pipeline.model_mismatch`` for the type-level enforcement of that
split.

Failed states are retained and logged rather than silently resampled: the
repository's evidence rules require failed hydraulic attempts to stay in their
denominators.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from research_pipeline.model_mismatch import (
    NominalParameters,
    TruthParameters,
    build_sensitivity,
    nominal_parameters_from_network,
    perturb_to_truth,
)
from research_pipeline.pilot_masks import CandidateMasks

# Assumed loading periods. These are modelling choices for a synthetic study, not
# calibrated diurnal factors from a real network.
DEMAND_PERIODS: dict[str, float] = {"low": 0.7, "medium": 1.0, "high": 1.3}

PARTITION_SIZES: dict[str, int] = {"design": 6, "validation": 6, "locked_test": 12}


@dataclass(frozen=True)
class PilotStateConfig:
    """Knobs for state generation; recorded verbatim into the run config."""

    seed: int = 20260802
    epsilon: float = 1e-5
    solver_tolerance: float = 1e-3
    state_demand_relative_sd: float = 0.10
    mismatch_roughness_relative_sd: float = 0.10
    mismatch_diameter_relative_sd: float = 0.05
    mismatch_demand_relative_sd: float = 0.15
    locked_test_mismatch_fraction: float = 0.5

    def as_dict(self) -> dict:
        return {
            "seed": int(self.seed),
            "epsilon": float(self.epsilon),
            "solver_tolerance": float(self.solver_tolerance),
            "state_demand_relative_sd": float(self.state_demand_relative_sd),
            "mismatch_roughness_relative_sd": float(self.mismatch_roughness_relative_sd),
            "mismatch_diameter_relative_sd": float(self.mismatch_diameter_relative_sd),
            "mismatch_demand_relative_sd": float(self.mismatch_demand_relative_sd),
            "locked_test_mismatch_fraction": float(self.locked_test_mismatch_fraction),
            "demand_periods": dict(DEMAND_PERIODS),
            "partition_sizes": dict(PARTITION_SIZES),
        }


@dataclass
class HydraulicState:
    """One independent hydraulic operating state."""

    state_id: str
    partition: str
    demand_period: str
    demand_multiplier: float
    seed: int
    is_model_mismatch: bool
    nominal: NominalParameters
    truth: TruthParameters
    A_nominal: np.ndarray | None = None
    baseline_converged: bool = False
    sensitivity_failed_columns: list[int] = field(default_factory=list)
    failure_reason: str | None = None

    @property
    def usable(self) -> bool:
        """A state is usable only if its design matrix was built without failures."""
        return self.A_nominal is not None and self.baseline_converged and not self.sensitivity_failed_columns

    def summary_row(self) -> dict:
        return {
            "state_id": self.state_id,
            "partition": self.partition,
            "demand_period": self.demand_period,
            "demand_multiplier": float(self.demand_multiplier),
            "seed": int(self.seed),
            "is_model_mismatch": bool(self.is_model_mismatch),
            "baseline_converged": bool(self.baseline_converged),
            "n_failed_sensitivity_columns": int(len(self.sensitivity_failed_columns)),
            "usable": bool(self.usable),
            "failure_reason": self.failure_reason or "",
        }


@dataclass
class StatePartitions:
    """All generated states, grouped by partition, plus the failure log."""

    design: list[HydraulicState]
    validation: list[HydraulicState]
    locked_test: list[HydraulicState]
    masks: CandidateMasks
    config: PilotStateConfig

    def all_states(self) -> list[HydraulicState]:
        return [*self.design, *self.validation, *self.locked_test]

    def usable(self, partition: str) -> list[HydraulicState]:
        return [state for state in getattr(self, partition) if state.usable]

    def design_matrices(self) -> list[np.ndarray]:
        """The ``A^(q)`` design matrices used by every design-time objective."""
        matrices = [state.A_nominal for state in self.usable("design")]
        if not matrices:
            raise RuntimeError("no usable design states; cannot run any design-time objective")
        return [np.asarray(m, dtype=float) for m in matrices]

    def state_table(self) -> pd.DataFrame:
        return pd.DataFrame([state.summary_row() for state in self.all_states()])

    def provenance(self) -> dict:
        table = self.state_table()
        return {
            **self.masks.provenance(),
            "config": self.config.as_dict(),
            "n_states_attempted": int(len(table)),
            "n_states_usable": int(table["usable"].sum()) if not table.empty else 0,
            "n_states_failed": int((~table["usable"]).sum()) if not table.empty else 0,
            "n_usable_by_partition": {
                partition: len(self.usable(partition)) for partition in ("design", "validation", "locked_test")
            },
        }


def _period_assignment(count: int) -> list[str]:
    """Spread states as evenly as possible across the three demand periods."""
    names = list(DEMAND_PERIODS)
    return [names[i % len(names)] for i in range(count)]


def _spatial_demand_pattern(base: NominalParameters, rng: np.random.Generator, relative_sd: float) -> np.ndarray:
    """Independently perturb each consumer node's demand, then rebalance the source."""
    demands = np.asarray(base.demands, dtype=float).copy()
    consumer = np.ones(demands.size, dtype=bool)
    consumer[0] = False
    if relative_sd > 0.0:
        sigma = np.sqrt(np.log1p(float(relative_sd) ** 2))
        multipliers = rng.lognormal(mean=-0.5 * sigma**2, sigma=sigma, size=int(np.count_nonzero(consumer)))
        demands[consumer] = demands[consumer] * multipliers
    demands[0] = -float(np.sum(demands[consumer]))
    return demands


def generate_states(
    network,
    masks: CandidateMasks,
    config: PilotStateConfig | None = None,
    verbose: bool = False,
) -> StatePartitions:
    """Generate and solve every partitioned hydraulic state.

    The design matrix for each state is built with all nodes as sensor rows, so any
    candidate layout can later be evaluated by slicing rows without re-solving the
    hydraulics.
    """
    config = config or PilotStateConfig()
    base_nominal = nominal_parameters_from_network(network)
    root_rng = np.random.default_rng(config.seed)

    partitions: dict[str, list[HydraulicState]] = {"design": [], "validation": [], "locked_test": []}
    for partition, size in PARTITION_SIZES.items():
        periods = _period_assignment(size)
        n_mismatch = int(round(size * config.locked_test_mismatch_fraction)) if partition == "locked_test" else 0
        for index in range(size):
            state_seed = int(root_rng.integers(0, 2**31 - 1))
            state_rng = np.random.default_rng(state_seed)
            period = periods[index]
            multiplier = DEMAND_PERIODS[period]

            demands = _spatial_demand_pattern(base_nominal, state_rng, config.state_demand_relative_sd) * multiplier
            nominal = NominalParameters(
                roughness=base_nominal.roughness,
                diameter=base_nominal.diameter,
                length=base_nominal.length,
                demands=demands,
            )

            # Mismatch states are the *last* n_mismatch of the locked-test partition,
            # so the matched/mismatched split is deterministic and inspectable.
            is_mismatch = partition == "locked_test" and index >= (size - n_mismatch)
            if is_mismatch:
                truth = perturb_to_truth(
                    nominal,
                    state_rng,
                    roughness_relative_sd=config.mismatch_roughness_relative_sd,
                    diameter_relative_sd=config.mismatch_diameter_relative_sd,
                    demand_relative_sd=config.mismatch_demand_relative_sd,
                )
            else:
                truth = TruthParameters(
                    roughness=nominal.roughness,
                    diameter=nominal.diameter,
                    length=nominal.length,
                    demands=nominal.demands,
                )

            state = HydraulicState(
                state_id=f"{partition}_{index:02d}",
                partition=partition,
                demand_period=period,
                demand_multiplier=float(multiplier),
                seed=state_seed,
                is_model_mismatch=bool(is_mismatch),
                nominal=nominal,
                truth=truth,
            )

            try:
                built = build_sensitivity(
                    network,
                    nominal,
                    sensor_nodes=None,
                    epsilon=config.epsilon,
                    solver_tolerance=config.solver_tolerance,
                )
                state.A_nominal = built["A"]
                state.baseline_converged = True
                state.sensitivity_failed_columns = [int(c) for c in built["failed_columns"]]
                if state.sensitivity_failed_columns:
                    state.failure_reason = f"{len(state.sensitivity_failed_columns)} sensitivity columns did not converge"
            except (RuntimeError, ValueError) as error:
                state.baseline_converged = False
                state.failure_reason = f"{type(error).__name__}: {error}"

            partitions[partition].append(state)
            if verbose:
                print(f"  {state.state_id}: period={period} usable={state.usable} {state.failure_reason or ''}".rstrip())

    return StatePartitions(
        design=partitions["design"],
        validation=partitions["validation"],
        locked_test=partitions["locked_test"],
        masks=masks,
        config=config,
    )


def save_state_summary(partitions: StatePartitions, output_dir: Path) -> Path:
    """Write the state table and provenance JSON, including failed states."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    table_path = output_dir / "pilot_states.csv"
    partitions.state_table().to_csv(table_path, index=False)
    (output_dir / "pilot_states_provenance.json").write_text(
        json.dumps(partitions.provenance(), indent=2) + "\n", encoding="utf-8"
    )
    return table_path
