"""Dataset and hydraulic-state plumbing for the Phase 4 eight-cell matrix.

Kept apart from :mod:`research_pipeline.experiment_matrix` so that the module
holding the *cell semantics* has no file I/O and no dependency on the state
generator: the semantics can then be tested against a toy state without touching
the dataset, and the loading here can be changed without any risk of moving what
a cell means.

Two decisions are made in this file and both are worth stating.

**The base state.** Phases 2B and 3 ran on the network's own demand vector, not
on a generated state. That state is carried into the matrix under the id
``base`` so ``LL0`` and ``NN0`` can be checked against those gates on *identical*
hydraulics rather than on a merely similar operating point. It is prepended to
the locked design rather than replacing any part of it.

**Mismatch is zeroed at the source.** The generated states come from the frozen
:class:`PilotStateConfig` design with the three mismatch standard deviations and
the locked-test mismatch fraction set to zero. Because ``perturb_to_truth`` draws
from the state's generator only *after* the spatial demand pattern has been
drawn, zeroing the mismatch leaves every state's nominal demands bit-identical to
the frozen design's; :func:`demand_pattern_equivalence` measures that rather than
assuming it. Only the demands are taken from the generated states -- their
``A_nominal`` is built by ``build_sensitivity`` at the production
``root_tolerance = 1e-9`` and is discarded here, because Phase 2A showed that
tolerance manufactures separability.
"""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from research_pipeline import experiment_matrix as xm

#: State id of the network's own demand vector -- the state Phases 2B and 3 used.
BASE_STATE_ID: str = "base"


def load_base(root: Path, dataset: str) -> dict:
    """Network, sensor layout, candidate set and pipe graph for one dataset."""
    from utils.loaders import load_network_from_json

    dataset_dir = Path(root) / "data" / "current" / dataset
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"dataset not found: {dataset_dir}")
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    graph = nx.Graph()
    graph.add_nodes_from(int(node) for node in network.nodes)
    graph.add_edges_from((int(a), int(b)) for a, b in network.edges)
    candidates = [index for index in range(network.num_nodes) if index != 0]
    return {
        "dataset": dataset,
        "dataset_dir": dataset_dir,
        "network": network,
        "sensors": sensors,
        "candidates": candidates,
        "graph": graph,
    }


def _matched_state_config(seed: int):
    """The frozen state design with every mismatch source set to zero."""
    from research_pipeline.pilot_state_generator import PilotStateConfig

    return PilotStateConfig(
        seed=int(seed),
        mismatch_roughness_relative_sd=0.0,
        mismatch_diameter_relative_sd=0.0,
        mismatch_demand_relative_sd=0.0,
        locked_test_mismatch_fraction=0.0,
    )


def generate_matched_states(base: dict, config: xm.MatrixConfig) -> dict:
    """All locked-design states, generated with parameter mismatch disabled.

    Returns ``{state_id: HydraulicState}``. The generator is asked for the whole
    design rather than for the requested subset, because the per-state seeds come
    from a single root stream and drawing a subset would change every state after
    the first omission.
    """
    from research_pipeline.pilot_masks import build_default_masks
    from research_pipeline.pilot_state_generator import generate_states

    masks = build_default_masks(base["network"].num_nodes)
    partitions = generate_states(
        base["network"], masks, _matched_state_config(config.state_design_seed), verbose=False
    )
    return {state.state_id: state for state in partitions.all_states()}


def full_state_ids() -> tuple[str, ...]:
    """``base`` plus the whole locked hydraulic-state design, in generation order."""
    from research_pipeline.pilot_state_generator import PARTITION_SIZES

    ids = [BASE_STATE_ID]
    for partition, size in PARTITION_SIZES.items():
        ids.extend(f"{partition}_{index:02d}" for index in range(size))
    return tuple(ids)


def build_state_specs(base: dict, config: xm.MatrixConfig) -> tuple[list[dict], dict]:
    """Picklable descriptors for the requested states, plus their source objects.

    The descriptor carries only the demand vector and the state's labels. Nothing
    derived from the production-tolerance Jacobian crosses into the run, and the
    descriptors are small enough to hand to every worker process.
    """
    requested = list(config.state_ids)
    needs_generated = any(state_id != BASE_STATE_ID for state_id in requested)
    generated = generate_matched_states(base, config) if needs_generated else {}

    specs: list[dict] = []
    sources: dict = {}
    for state_id in requested:
        if state_id == BASE_STATE_ID:
            specs.append(
                {
                    "state_id": BASE_STATE_ID,
                    "partition": "base",
                    "demand_period": "base",
                    "demand_multiplier": 1.0,
                    "demands": np.asarray(base["network"].demands, dtype=float).tolist(),
                    "frozen_design_usable": True,
                    "frozen_design_failure_reason": "",
                    "provenance": "the network's own demand vector -- the state Phases 2B and 3 used",
                }
            )
            continue
        if state_id not in generated:
            raise KeyError(f"unknown state id: {state_id}")
        state = generated[state_id]
        # ``usable`` is a verdict on the state generator's *own* sensitivity build,
        # which runs at the production ``root_tolerance = 1e-9`` and is discarded
        # here. It is recorded so the divergence from the frozen benchmark's state
        # set is visible in the manifest, but it does not decide inclusion: this
        # phase builds its own Jacobian at the validated tolerance and judges the
        # state on that build. One state (``locked_test_01``) fails the production
        # build and succeeds at the validated tolerance; the reverse also occurs,
        # for the MINPACK-flag reason documented in ``make_validated_probe``.
        specs.append(
            {
                "state_id": state.state_id,
                "partition": state.partition,
                "demand_period": state.demand_period,
                "demand_multiplier": float(state.demand_multiplier),
                "demands": np.asarray(state.nominal.demands, dtype=float).tolist(),
                "frozen_design_usable": bool(state.usable),
                "frozen_design_failure_reason": state.failure_reason or "",
                "provenance": "locked pilot state design, parameter mismatch set to zero",
            }
        )
        sources[state_id] = state
    return specs, sources


def state_context_from_spec(base: dict, spec: dict, config: xm.MatrixConfig) -> xm.StateContext:
    """Build the probe and the validated Jacobian for one state descriptor."""
    return xm.build_state_context(
        base["network"],
        base["sensors"],
        base["candidates"],
        base["graph"],
        spec["state_id"],
        np.asarray(spec["demands"], dtype=float),
        config,
        partition=spec["partition"],
        demand_period=spec["demand_period"],
        demand_multiplier=float(spec["demand_multiplier"]),
    )


def demand_pattern_equivalence(base: dict, config: xm.MatrixConfig) -> pd.DataFrame:
    """Do the mismatch-zeroed states have the frozen design's demand patterns?

    The claim being checked is that zeroing the mismatch standard deviations
    changes only ``truth``, never ``nominal``. It holds because the demand pattern
    is drawn from the state's generator before ``perturb_to_truth`` is called, so
    removing that call cannot reach backwards -- but "it holds because of the
    order of two calls" is exactly the kind of reasoning that should be measured
    rather than trusted, since a later edit to the generator would break it
    silently.
    """
    from research_pipeline.pilot_masks import build_default_masks
    from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states

    masks = build_default_masks(base["network"].num_nodes)
    frozen = generate_states(
        base["network"], masks, PilotStateConfig(seed=int(config.state_design_seed)), verbose=False
    )
    matched = generate_matched_states(base, config)

    rows: list[dict] = []
    for state in frozen.all_states():
        other = matched[state.state_id]
        nominal_a = np.asarray(state.nominal.demands, dtype=float)
        nominal_b = np.asarray(other.nominal.demands, dtype=float)
        rows.append(
            {
                "state_id": state.state_id,
                "partition": state.partition,
                "demand_period": state.demand_period,
                "frozen_is_model_mismatch": bool(state.is_model_mismatch),
                "matched_is_model_mismatch": bool(other.is_model_mismatch),
                "nominal_demands_bitwise_identical": bool(np.array_equal(nominal_a, nominal_b)),
                "max_abs_nominal_demand_difference": float(np.max(np.abs(nominal_a - nominal_b))),
                "matched_truth_equals_nominal": bool(
                    np.array_equal(
                        np.asarray(other.truth.demands, dtype=float),
                        np.asarray(other.nominal.demands, dtype=float),
                    )
                    and np.array_equal(
                        np.asarray(other.truth.roughness, dtype=float),
                        np.asarray(other.nominal.roughness, dtype=float),
                    )
                    and np.array_equal(
                        np.asarray(other.truth.diameter, dtype=float),
                        np.asarray(other.nominal.diameter, dtype=float),
                    )
                ),
            }
        )
    return pd.DataFrame(rows)
