"""Load checksum-verified arms and preserve physical candidate identity."""
from dataclasses import dataclass

import numpy as np
from network_design.build_localisation_validation import load_context

from representation_study.config import CONFIG
from representation_study.gates import require, solver_tolerances


@dataclass(frozen=True)
class Case:
    state: int
    state_position: int
    location: str
    location_index: int
    fraction: float
    source_scenario: int

    @property
    def case_id(self):
        return f"s{self.state}_{self.location}_f{self.fraction:.2f}"


def study_context():
    context = load_context()
    require(tuple(context.identities["sensor_parent_node_ids"]) == CONFIG.sensor_ids, "sensor_identity")
    require(tuple(context.equivalence.location_parent_node_ids) == CONFIG.candidate_ids, "candidate_identity")
    for arm in context.arms.values():
        solver_tolerances(arm.solver)
    return context


def cases(context):
    state_ids = [int(s) for s in context.states.state_ids]
    return [Case(state, state_ids.index(state), location, i, fraction,
                 i * len(CONFIG.retained_magnitudes) + CONFIG.retained_magnitudes.index(0.05 if fraction == 0.01 else fraction))
            for state in CONFIG.states for i, location in enumerate(CONFIG.candidate_ids) for fraction in CONFIG.magnitudes]


def arm_layout(context, name):
    mapping = context.arm_indices[name]
    return [mapping[n] for n in CONFIG.sensor_ids], [mapping[n] for n in CONFIG.candidate_ids]


def consumer_total(demands):
    """Preserve packed summation order; exclude the toy's signed source demand."""
    values = np.asarray(demands, dtype=float)
    return float(np.sum(values) if values[0] == 0.0 else np.sum(values[1:]))
