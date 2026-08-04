"""Independent leak-candidate and sensor-candidate masks for the placement pilot.

The rejection pilot requires two boolean masks that are stored separately and are
never inferred from one another:

- ``leak_candidate_mask``: which nodes may host a synthetic leak.
- ``sensor_candidate_mask``: which nodes may host a sensor.

The two masks may overlap but are not identical in general, and neither is
derived from the other at read time. Conflating them is the specific failure this
module exists to prevent: a node can be measurable without being a plausible leak
site, and vice versa.

Every consumer that writes a result file must emit ``n_total_nodes``,
``n_leak_candidates``, and ``n_sensor_candidates`` explicitly; use
:meth:`CandidateMasks.provenance` to produce those fields.

The default builder excludes the fixed source/reference node from both masks,
matching the repository-wide policy also enforced by
``research_pipeline.sensor_placement.sensor_placement_candidates``. This module
deliberately does not import ``sensor_placement`` (which pulls in matplotlib and
the wider analysis stack); ``tests/test_pilot_methods.py`` asserts that the two
default source-node constants stay in agreement.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_SOURCE_REFERENCE_NODE = 0


def _as_bool_mask(values: np.ndarray | list[bool], num_nodes: int, name: str) -> np.ndarray:
    mask = np.asarray(values, dtype=bool)
    if mask.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional; got shape {mask.shape}")
    if mask.size != num_nodes:
        raise ValueError(f"{name} must have length {num_nodes}; got {mask.size}")
    return mask


@dataclass(frozen=True)
class CandidateMasks:
    """Two independently stored boolean candidate masks over the same node set."""

    leak_candidate_mask: np.ndarray
    sensor_candidate_mask: np.ndarray
    source_reference_node: int = DEFAULT_SOURCE_REFERENCE_NODE

    def __post_init__(self) -> None:
        leak = _as_bool_mask(self.leak_candidate_mask, len(self.leak_candidate_mask), "leak_candidate_mask")
        sensor = _as_bool_mask(self.sensor_candidate_mask, leak.size, "sensor_candidate_mask")
        object.__setattr__(self, "leak_candidate_mask", leak)
        object.__setattr__(self, "sensor_candidate_mask", sensor)
        object.__setattr__(self, "source_reference_node", int(self.source_reference_node))

    @property
    def n_total_nodes(self) -> int:
        return int(self.leak_candidate_mask.size)

    @property
    def n_leak_candidates(self) -> int:
        return int(np.count_nonzero(self.leak_candidate_mask))

    @property
    def n_sensor_candidates(self) -> int:
        return int(np.count_nonzero(self.sensor_candidate_mask))

    def leak_candidate_indices(self) -> list[int]:
        """Node indices eligible to host a synthetic leak."""
        return [int(i) for i in np.flatnonzero(self.leak_candidate_mask)]

    def sensor_candidate_indices(self) -> list[int]:
        """Node indices eligible to host a sensor."""
        return [int(i) for i in np.flatnonzero(self.sensor_candidate_mask)]

    def provenance(self) -> dict[str, int]:
        """Mask sizes for result-file headers; required on every pilot output."""
        return {
            "n_total_nodes": self.n_total_nodes,
            "n_leak_candidates": self.n_leak_candidates,
            "n_sensor_candidates": self.n_sensor_candidates,
            "source_reference_node": int(self.source_reference_node),
        }


def build_default_masks(
    num_nodes: int,
    source_reference_node: int = DEFAULT_SOURCE_REFERENCE_NODE,
    leak_candidate_indices: list[int] | None = None,
    sensor_candidate_indices: list[int] | None = None,
) -> CandidateMasks:
    """Build masks, excluding the fixed source/reference node from both by default.

    Explicit index lists are honoured as given except that the source/reference
    node is always removed: it has zero leak sensitivity and is not a deployable
    sensor site, so admitting it would silently corrupt both the design objective
    and the localisation denominators.
    """
    num_nodes = int(num_nodes)
    if num_nodes <= 0:
        raise ValueError(f"num_nodes must be positive; got {num_nodes}")
    source = int(source_reference_node)

    def _mask_from(indices: list[int] | None) -> np.ndarray:
        mask = np.zeros(num_nodes, dtype=bool)
        if indices is None:
            mask[:] = True
        else:
            for index in indices:
                index = int(index)
                if not 0 <= index < num_nodes:
                    raise ValueError(f"candidate index {index} outside node range [0, {num_nodes})")
                mask[index] = True
        if 0 <= source < num_nodes:
            mask[source] = False
        return mask

    return CandidateMasks(
        leak_candidate_mask=_mask_from(leak_candidate_indices),
        sensor_candidate_mask=_mask_from(sensor_candidate_indices),
        source_reference_node=source,
    )
