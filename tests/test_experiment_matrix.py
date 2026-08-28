"""Contract tests for the Phase 4 eight-cell experiment matrix.

The design of the experiment rests on four controls that are invisible in the
output tables: identical leak cases across cells, identical noise realisations
across paired noisy cells, a tie-break stream that does not know which cell it is
in, and parameter mismatch being absent rather than merely small. Every one of
those is a property of *how* the numbers were produced, so none of them can be
checked after the fact by looking at a result. They are pinned here instead.

Most tests run against a toy probe with an analytically known answer, so a
failure points at the matrix logic rather than at the hydraulics. The three
marked ``real_dataset`` run the actual network, because the reproduction claims
against Phases 2B and 3 are claims about the real Jacobian and cannot be made on
a toy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from research_pipeline import estimator_validation as ev
from research_pipeline import experiment_matrix as xm

pytestmark = pytest.mark.filterwarnings("ignore::RuntimeWarning")


# --- toy fixtures --------------------------------------------------------------


class ToyProbe:
    """A nonlinear forward model with a Hazen-Williams-like exponent.

    ``response_i(q) = C[i, j] * q**0.54`` is strictly increasing and unimodal in
    the fitting objective, which is enough to exercise the whole matrix while
    keeping every expected answer derivable by hand. Columns 2 and 3 are made
    exactly identical so the structural-tie path is exercised too.
    """

    def __init__(self, coefficients: np.ndarray, sensor_nodes: list[int], exponent: float = 0.54):
        self.coefficients = np.asarray(coefficients, dtype=float)
        self.sensor_nodes = list(sensor_nodes)
        self.exponent = float(exponent)
        self.solver = type(
            "Solver",
            (),
            {"tolerance": 1e-3, "num_nodes": self.coefficients.shape[1], "network": None},
        )()

    def full_heads(self, node: int, magnitude: float):
        response = self.coefficients[:, int(node)] * (max(float(magnitude), 0.0) ** self.exponent)
        full = np.zeros(max(self.sensor_nodes) + 1, dtype=float)
        full[self.sensor_nodes] = response
        return full, {"converged": True, "residual": 1e-17}

    def response(self, node: int, magnitude: float) -> np.ndarray:
        full, _ = self.full_heads(node, magnitude)
        return full[self.sensor_nodes]


@pytest.fixture
def toy_state() -> xm.StateContext:
    rng = np.random.default_rng(20260828)
    coefficients = rng.random((4, 6)) + 0.5
    coefficients[:, 3] = coefficients[:, 2]
    candidates = [1, 2, 3, 4, 5]
    probe = ToyProbe(coefficients, sensor_nodes=[0, 1, 2, 3])

    config = xm.MatrixConfig(state_ids=("toy",), n_noise_replicates=2, magnitude_fractions=(0.1, 0.2))
    # ``A`` here is the exact linear part of the toy model at unit magnitude, so
    # the linear and nonlinear generators differ by the toy's own curvature --
    # which is what makes the off-diagonal cells non-trivial.
    A = np.zeros((4, 6), dtype=float)
    A[:, :] = coefficients
    classes = [[1], [2, 3], [4], [5]]
    fold = {1: 1, 2: 2, 3: 2, 4: 4, 5: 5}
    hop = np.abs(np.subtract.outer(candidates, candidates)).astype(float)
    return xm.StateContext(
        state_id="toy",
        partition="toy",
        demand_period="toy",
        demand_multiplier=1.0,
        demands=np.array([-1.0, 0.25, 0.25, 0.25, 0.25, 0.0]),
        network=object(),
        sensors=[0, 1, 2, 3],
        candidates=candidates,
        A=A,
        total_demand=1.0,
        fold=fold,
        classes=classes,
        hop=hop,
        config=config,
        probe=probe,
    )


@pytest.fixture
def toy_config(toy_state: xm.StateContext) -> xm.MatrixConfig:
    return toy_state.config


# --- cell semantics ------------------------------------------------------------


def test_the_eight_cells_are_the_full_factorial() -> None:
    """Two generation models x two inversion models x noise, with no duplicates."""
    assert len(xm.CELLS) == 8
    assert len({cell.cell_id for cell in xm.CELLS}) == 8
    factors = {
        (cell.generation_model, cell.inversion_model, cell.noise_enabled) for cell in xm.CELLS
    }
    assert factors == {
        (generation, inversion, noise)
        for generation in ("linear", "nonlinear")
        for inversion in ("linear", "nonlinear")
        for noise in (False, True)
    }


@pytest.mark.parametrize("cell", xm.CELLS, ids=[cell.cell_id for cell in xm.CELLS])
def test_cell_id_encodes_its_own_factor_levels(cell: xm.CellSpec) -> None:
    """``NLN`` must mean nonlinear-generation, linear-inversion, noisy -- always."""
    assert cell.cell_id[0] == ("L" if cell.generation_model == "linear" else "N")
    assert cell.cell_id[1] == ("L" if cell.inversion_model == "linear" else "N")
    assert cell.cell_id[2] == ("N" if cell.noise_enabled else "0")
    assert xm.resolve_cell(cell.generation_model, cell.inversion_model, cell.noise_enabled) is cell


def test_linear_generation_is_exactly_q_times_the_column(toy_state: xm.StateContext) -> None:
    clean = xm.generate_clean_observations(toy_state, true_node=4, magnitude=0.3)
    expected = 0.3 * toy_state.A_S[:, toy_state.position[4]]
    assert np.array_equal(clean["linear"], expected)


def test_nonlinear_generation_is_the_probe_response(toy_state: xm.StateContext) -> None:
    clean = xm.generate_clean_observations(toy_state, true_node=4, magnitude=0.3)
    assert np.array_equal(clean["nonlinear"], toy_state.probe.response(4, 0.3))


def test_noise_free_cells_receive_the_clean_observation_unmodified(
    toy_state: xm.StateContext,
) -> None:
    clean = xm.generate_clean_observations(toy_state, true_node=4, magnitude=0.3)
    noise = np.array([1.0, 1.0, 1.0, 1.0])
    for cell in xm.CELLS:
        y = xm.observation_for_cell(cell, clean, noise)
        expected = clean[cell.generation_model] + (noise if cell.noise_enabled else 0.0)
        assert np.array_equal(y, expected)


def test_a_noisy_cell_without_a_noise_vector_is_an_error(toy_state: xm.StateContext) -> None:
    clean = xm.generate_clean_observations(toy_state, true_node=4, magnitude=0.3)
    with pytest.raises(ValueError, match="noisy cell"):
        xm.observation_for_cell(xm.CELL_BY_ID["NNN"], clean, None)


def test_run_case_emits_only_the_cells_matching_its_noise_state(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    clean_rows = xm.run_case(toy_state, 4, 0.1, xm.CLEAN_REPLICATE, toy_config)
    noisy_rows = xm.run_case(toy_state, 4, 0.1, 0, toy_config)
    assert {row["cell_id"] for row in clean_rows} == {"LL0", "LN0", "NL0", "NN0"}
    assert {row["cell_id"] for row in noisy_rows} == {"LLN", "LNN", "NLN", "NNN"}
    assert all(row["noise_enabled"] is False for row in clean_rows)
    assert all(row["noise_enabled"] is True for row in noisy_rows)


def test_every_row_carries_its_cell_id_and_case_identity(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    rows = xm.run_case(toy_state, 4, 0.2, 1, toy_config)
    required = {
        "cell_id", "generation_model", "inversion_model", "noise_enabled", "state_id",
        "true_node", "magnitude_fraction", "true_magnitude_m3s", "replicate", "method",
        "predicted_node", "true_node_rank", "structural_class_id", "candidate_tier",
        "q_hat_predicted", "q_hat_at_upper_bound", "margin_to_distinguishable",
    }
    for row in rows:
        assert required <= set(row)
        assert row["true_node"] == 4
        assert row["replicate"] == 1
        assert row["magnitude_fraction"] == 0.2


def test_all_cells_of_a_case_describe_the_same_leak(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    """The control that makes cell-to-cell differences interpretable at all."""
    frame = pd.DataFrame(xm.run_case(toy_state, 5, 0.2, 0, toy_config))
    assert frame["true_node"].nunique() == 1
    assert frame["true_magnitude_m3s"].nunique() == 1
    assert frame["state_id"].nunique() == 1


# --- noise pairing -------------------------------------------------------------


def test_noise_is_identical_across_paired_cells(toy_config: xm.MatrixConfig) -> None:
    """The noise key must be a function of the case alone."""
    vectors = [
        xm.measurement_noise(toy_config, "toy", 4, 0.1, 0, 12) for _ in range(4)
    ]
    for vector in vectors[1:]:
        assert np.array_equal(vector, vectors[0])


@pytest.mark.parametrize(
    "changed",
    [
        {"state_id": "other"},
        {"true_node": 5},
        {"magnitude_fraction": 0.2},
        {"replicate": 1},
    ],
)
def test_noise_differs_when_any_part_of_the_case_differs(
    toy_config: xm.MatrixConfig, changed: dict
) -> None:
    """Pairing must not be achieved by handing every case the same draw."""
    keys = {"state_id": "toy", "true_node": 4, "magnitude_fraction": 0.1, "replicate": 0}
    reference = xm.measurement_noise(toy_config, **keys, n_sensors=12)
    other = xm.measurement_noise(toy_config, **{**keys, **changed}, n_sensors=12)
    assert not np.array_equal(reference, other)


def test_the_clean_replicate_and_replicate_zero_are_different_keys(
    toy_config: xm.MatrixConfig,
) -> None:
    """``CLEAN_REPLICATE = -1`` is shifted, not clipped, into the key space."""
    assert xm.replicate_key(xm.CLEAN_REPLICATE) == 0
    assert xm.replicate_key(0) == 1
    clean = xm.tie_generator(toy_config, "toy", 4, 0.1, xm.CLEAN_REPLICATE, "ridge").random(4)
    first = xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "ridge").random(4)
    assert not np.array_equal(clean, first)


def test_paired_noisy_cells_see_the_same_perturbation(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    """Both linear-generated and both nonlinear-generated cells add the same vector.

    Stated as an equality on the *assembled observation* rather than on the
    recovered difference: ``(a + n) - a`` is not bitwise ``n`` in floating point,
    so a difference-based test would fail for a reason that has nothing to do with
    the pairing it is meant to check.
    """
    clean = xm.generate_clean_observations(toy_state, 4, 0.2)
    noise = xm.measurement_noise(toy_config, "toy", 4, 0.2, 0, toy_state.n_sensors)
    assert np.array_equal(
        xm.observation_for_cell(xm.CELL_BY_ID["LLN"], clean, noise), clean["linear"] + noise
    )
    assert np.array_equal(
        xm.observation_for_cell(xm.CELL_BY_ID["NLN"], clean, noise), clean["nonlinear"] + noise
    )


# --- tie RNG -------------------------------------------------------------------


def test_tie_stream_is_reproducible_for_the_same_case_and_method(
    toy_config: xm.MatrixConfig,
) -> None:
    first = xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "ridge").random(16)
    again = xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "ridge").random(16)
    assert np.array_equal(first, again)


def test_tie_stream_takes_no_cell_argument(toy_config: xm.MatrixConfig) -> None:
    """The signature is the guarantee: a cell id cannot be keyed in by accident."""
    import inspect

    parameters = set(inspect.signature(xm.tie_generator).parameters)
    assert "cell" not in parameters and "cell_id" not in parameters
    assert set(inspect.signature(xm.measurement_noise).parameters).isdisjoint({"cell", "cell_id"})


def test_tie_stream_differs_across_methods(toy_config: xm.MatrixConfig) -> None:
    ridge = xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "ridge").random(16)
    lasso = xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "lasso").random(16)
    assert not np.array_equal(ridge, lasso)


def test_an_unregistered_method_cannot_get_a_tie_stream(toy_config: xm.MatrixConfig) -> None:
    with pytest.raises(ValueError, match="unknown method"):
        xm.tie_generator(toy_config, "toy", 4, 0.1, 0, "not_an_estimator")


def test_a_magnitude_outside_the_design_cannot_be_keyed(toy_config: xm.MatrixConfig) -> None:
    with pytest.raises(ValueError, match="not in the design"):
        xm.fraction_index(toy_config, 0.15)


# --- parameter mismatch --------------------------------------------------------


class _Parameters:
    def __init__(self, roughness, diameter, length, demands):
        self.roughness = np.asarray(roughness, dtype=float)
        self.diameter = np.asarray(diameter, dtype=float)
        self.length = np.asarray(length, dtype=float)
        self.demands = np.asarray(demands, dtype=float)


class _SourceState:
    def __init__(self, nominal, truth, is_model_mismatch=False):
        self.nominal = nominal
        self.truth = truth
        self.is_model_mismatch = is_model_mismatch


def _matched_source(demands: np.ndarray) -> _SourceState:
    nominal = _Parameters([100.0], [0.1], [50.0], demands)
    truth = _Parameters([100.0], [0.1], [50.0], demands)
    return _SourceState(nominal, truth)


def test_mismatch_assertion_passes_when_truth_equals_nominal(
    toy_state: xm.StateContext,
) -> None:
    toy_state.probe.solver.network = toy_state.network
    record = xm.mismatch_assertion(toy_state, source_state=_matched_source(toy_state.demands))
    assert record["elementwise_checked"] is True
    assert record["roughness_mismatch_relative_sd"] == 0.0
    assert record["diameter_mismatch_relative_sd"] == 0.0
    assert record["demand_mismatch_relative_sd"] == 0.0


@pytest.mark.parametrize("field", ["roughness", "diameter", "demands"])
def test_mismatch_assertion_raises_on_any_perturbed_parameter(
    toy_state: xm.StateContext, field: str
) -> None:
    """A mismatch left switched on must stop the run, not colour a column."""
    toy_state.probe.solver.network = toy_state.network
    source = _matched_source(toy_state.demands)
    perturbed = np.asarray(getattr(source.truth, field), dtype=float).copy()
    perturbed[0] *= 1.01
    setattr(source.truth, field, perturbed)
    with pytest.raises(AssertionError, match="parameter mismatch is not disabled"):
        xm.mismatch_assertion(toy_state, source_state=source)


def test_mismatch_assertion_rejects_a_state_flagged_as_mismatched(
    toy_state: xm.StateContext,
) -> None:
    toy_state.probe.solver.network = toy_state.network
    source = _matched_source(toy_state.demands)
    source.is_model_mismatch = True
    with pytest.raises(AssertionError, match="is_model_mismatch"):
        xm.mismatch_assertion(toy_state, source_state=source)


# --- determinism ---------------------------------------------------------------


def test_rerunning_a_case_reproduces_it_exactly(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    first = pd.DataFrame(xm.run_case(toy_state, 2, 0.1, 0, toy_config))
    second = pd.DataFrame(xm.run_case(toy_state, 2, 0.1, 0, toy_config))
    pd.testing.assert_frame_equal(first, second)


def test_case_order_does_not_affect_a_case(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    """Every draw is keyed by the case, so running B first cannot change A.

    This is what makes the parallel sweep safe: work units may complete in any
    order and the result must not depend on it.
    """
    forward = pd.DataFrame(xm.run_case(toy_state, 4, 0.1, 0, toy_config))
    xm.run_case(toy_state, 5, 0.2, 1, toy_config)
    xm.run_case(toy_state, 2, 0.1, 1, toy_config)
    repeated = pd.DataFrame(xm.run_case(toy_state, 4, 0.1, 0, toy_config))
    pd.testing.assert_frame_equal(forward, repeated)


# --- structural ties and the magnitude bound -----------------------------------


def test_a_structural_twin_pair_is_returned_as_one_tie_block(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    """Candidates 2 and 3 have identical columns, so neither may be named alone."""
    rows = [
        row
        for row in xm.run_case(toy_state, 2, 0.1, xm.CLEAN_REPLICATE, toy_config)
        if row["cell_id"] == "NN0"
    ]
    assert len(rows) == 1
    row = rows[0]
    assert sorted(int(node) for node in row["tie_set_nodes"].split(",")) == [2, 3]
    assert row["true_node_in_tie_set"] is True
    assert row["tie_set_is_union_of_classes"] is True
    assert row["degeneracy_aware_correct"] is True


def test_the_nonlinear_magnitude_never_exceeds_the_bound(
    toy_state: xm.StateContext, toy_config: xm.MatrixConfig
) -> None:
    rows = [
        row
        for row in xm.run_case(toy_state, 4, 0.2, xm.CLEAN_REPLICATE, toy_config)
        if row["cell_id"] == "NN0"
    ]
    row = rows[0]
    assert row["q_hat_predicted"] <= toy_state.max_magnitude * (1.0 + 1e-12)
    assert row["nonlinear_magnitude_upper_bound_m3s"] == pytest.approx(
        toy_config.max_magnitude_multiple * toy_state.total_demand
    )


def test_a_censored_fit_is_flagged_rather_than_hidden(toy_state: xm.StateContext) -> None:
    """Squeezing the bound below the true magnitude must set the censoring flag.

    The study rule is that a fit at the bound is reported, never made to go away
    by raising the bound, so the flag has to fire when the bound actually binds.
    """
    tight = xm.MatrixConfig(
        state_ids=("toy",),
        magnitude_fractions=toy_state.config.magnitude_fractions,
        max_magnitude_multiple=0.05,
    )
    state = xm.StateContext(
        state_id=toy_state.state_id,
        partition=toy_state.partition,
        demand_period=toy_state.demand_period,
        demand_multiplier=toy_state.demand_multiplier,
        demands=toy_state.demands,
        network=toy_state.network,
        sensors=toy_state.sensors,
        candidates=toy_state.candidates,
        A=toy_state.A,
        total_demand=toy_state.total_demand,
        fold=toy_state.fold,
        classes=toy_state.classes,
        hop=toy_state.hop,
        config=tight,
        probe=toy_state.probe,
    )
    rows = xm.run_point_estimation_cell(
        "nonlinear", "nonlinear", False, state, 4, 0.2, xm.CLEAN_REPLICATE, tight
    )
    assert rows[0]["q_hat_at_upper_bound"] is True
    assert rows[0]["n_fits_at_upper_bound"] >= 1


# --- margins and aggregation ---------------------------------------------------


def test_the_distinguishable_margin_skips_the_winners_structural_class(
    toy_state: xm.StateContext,
) -> None:
    """A twin's score is not a "second candidate" -- it is the same candidate."""
    scores = np.array([1.0, 9.0, 9.0, 2.0, 0.5])  # candidates 1..5; 2 and 3 are twins
    margins = xm.score_margins(toy_state, scores, winner_index=1)
    assert margins["margin_raw"] == pytest.approx(0.0)
    assert margins["margin_to_distinguishable"] == pytest.approx(7.0)
    assert margins["n_in_winner_structural_class"] == 2


def test_summarise_reports_every_required_view() -> None:
    frame = pd.DataFrame(
        {
            "cell_id": ["LL0"] * 4,
            "method": ["ridge"] * 4,
            "exact_correct": [True, False, True, False],
            "degeneracy_aware_correct": [True, True, True, False],
            "is_structural_singleton": [True, False, True, True],
            "candidate_tier": ["separable", "structural_equivalent", "noise_equivalent", "separable"],
            "graph_distance_error": [0.0, 1.0, 0.0, 3.0],
            "true_node_rank": [1, 2, 1, 7],
            "margin_to_distinguishable": [1.0, 0.5, 2.0, 0.1],
            "support_size": [1, 3, 1, 5],
            "n_solver_fallback_or_unconverged": [0, 0, 0, 0],
            "q_hat_predicted": [1.0, 1.1, 0.9, 2.0],
            "true_magnitude_m3s": [1.0, 1.0, 1.0, 1.0],
            "q_hat_at_upper_bound": [False, False, False, False],
        }
    )
    summary = xm.summarise(frame).iloc[0]
    assert summary["raw_exact_accuracy"] == pytest.approx(0.5)
    assert summary["degeneracy_aware_accuracy"] == pytest.approx(0.75)
    assert summary["singleton_conditioned_accuracy"] == pytest.approx(2 / 3)
    assert summary["separable_conditioned_accuracy"] == pytest.approx(0.5)
    assert summary["structural_conditioned_accuracy"] == pytest.approx(0.0)
    assert summary["within_2_hop_accuracy"] == pytest.approx(0.75)
    assert summary["median_graph_distance"] == pytest.approx(0.5)
    assert summary["median_true_node_rank"] == pytest.approx(1.5)
    assert summary["top_2_recall"] == pytest.approx(0.75)
    assert summary["magnitude_bias"] == pytest.approx(0.25)


# --- the real network ----------------------------------------------------------


@pytest.fixture(scope="module")
def real_state():
    """The ``base`` state: the network's own demands, at the validated tolerance."""
    from pathlib import Path

    from research_pipeline import estimator_matrix_support as ems

    root = Path(__file__).resolve().parents[1]
    config = xm.MatrixConfig(state_ids=("base",), n_noise_replicates=1)
    base = ems.load_base(root, config.dataset)
    specs, _ = ems.build_state_specs(base, config)
    return ems.state_context_from_spec(base, specs[0], config), config


def test_ll0_nearest_signature_reproduces_the_phase2b_score(real_state) -> None:
    """``LL0`` must be the cell Phase 2B validated, bit for bit.

    Checked on the score rather than on the prediction: the two phases key their
    seeded tie-breaks differently, so which member of a structural class is named
    is allowed to differ, while the score vector the naming is derived from is
    not.
    """
    state, config = real_state
    magnitude = state.magnitude(0.10)
    index = state.position[4]
    y = magnitude * state.A_S[:, index]
    reproduced = ev.nearest_signature_production(state.A_S, y, config.noise_sd)

    rows = xm.run_point_estimation_cell(
        "linear", "linear", False, state, 4, 0.10, xm.CLEAN_REPLICATE, config
    )
    row = next(r for r in rows if r["method"] == "nearest_signature")
    assert row["true_node_score"] == reproduced[index]
    assert row["max_score"] == float(np.max(reproduced))
    assert row["exact_correct"] is True


def test_nn0_recovers_the_phase3_structural_class(real_state) -> None:
    """Node 1's tie set must be exactly ``{1, 5}`` -- the Phase 2A class."""
    state, config = real_state
    rows = xm.run_point_estimation_cell(
        "nonlinear", "nonlinear", False, state, 1, 0.10, xm.CLEAN_REPLICATE, config
    )
    row = rows[0]
    assert sorted(int(node) for node in row["tie_set_nodes"].split(",")) == [1, 5]
    assert row["true_node_in_tie_set"] is True
    assert row["degeneracy_aware_correct"] is True
    assert row["true_node_relative_residual"] < 1e-9
    assert row["n_hydraulic_residual_failures"] == 0


def test_nn0_recovers_a_separable_node_and_its_magnitude(real_state) -> None:
    state, config = real_state
    rows = xm.run_point_estimation_cell(
        "nonlinear", "nonlinear", False, state, 37, 0.10, xm.CLEAN_REPLICATE, config
    )
    row = rows[0]
    assert row["predicted_node"] == 37
    assert row["exact_correct"] is True
    assert row["tie_set_size"] == 1
    assert row["q_hat_predicted"] == pytest.approx(state.magnitude(0.10), rel=1e-9)
    assert row["q_hat_at_upper_bound"] is False


def test_the_four_noisy_cells_of_a_real_case_share_one_noise_vector(real_state) -> None:
    """End-to-end: the linear and nonlinear observations differ by the same delta."""
    state, config = real_state
    clean = xm.generate_clean_observations(state, 37, state.magnitude(0.10))
    noise = xm.measurement_noise(config, state.state_id, 37, 0.10, 0, state.n_sensors)
    observed = {
        cell.cell_id: xm.observation_for_cell(cell, clean, noise)
        for cell in xm.CELLS
        if cell.noise_enabled
    }
    assert np.array_equal(observed["LLN"], observed["LNN"])
    assert np.array_equal(observed["NLN"], observed["NNN"])
    assert np.array_equal(observed["LLN"], clean["linear"] + noise)
    assert np.array_equal(observed["NLN"], clean["nonlinear"] + noise)


# --- the baseline acceptance criterion -----------------------------------------


class _FlagLiarSolver:
    """A solver that returns an excellent residual and a false convergence flag.

    This is the exact behaviour MINPACK's ``hybr`` shows at
    ``root_tolerance = 1e-14``: "xtol is too small, no further improvement is
    possible", ``success = False``, and a continuity residual around ``1e-17``.
    """

    num_nodes = 3
    tolerance = 1e-3

    def __init__(self, residual: float, converged: bool):
        self.residual = float(residual)
        self.converged = bool(converged)
        self.network = object()

    def solve(self, demands, leaks=None, initial_heads=None):
        heads = np.zeros(self.num_nodes, dtype=float)
        if leaks is not None:
            heads = -np.asarray(leaks, dtype=float)
        return {
            "heads": heads,
            "converged": self.converged,
            "residual": self.residual,
            "message": "xtol is too small, no further improvement is possible",
        }


def test_a_pessimistic_convergence_flag_does_not_reject_an_excellent_solve() -> None:
    """The Phase 3 finding, pinned: judge the residual, not MINPACK's opinion."""
    solver = _FlagLiarSolver(residual=2.1e-17, converged=False)
    probe, record = xm.make_validated_probe(solver, np.zeros(3), [0, 1])
    assert record["baseline_flag_converged"] is False
    assert record["baseline_accepted_by_residual"] is True
    assert record["baseline_residual"] == pytest.approx(2.1e-17)
    assert probe.baseline_heads.shape == (3,)


def test_a_genuinely_unconverged_baseline_is_still_rejected() -> None:
    """Relaxing the flag must not relax the residual: a real failure still stops."""
    solver = _FlagLiarSolver(residual=1.0, converged=True)
    with pytest.raises(RuntimeError, match="outside the solver tolerance"):
        xm.make_validated_probe(solver, np.zeros(3), [0, 1])


def test_the_jacobian_recomputation_check_is_bitwise_on_the_real_network(real_state) -> None:
    """``A`` must be reproducible from the probe it was built with."""
    state, _ = real_state
    diagnostics = state.diagnostics
    assert diagnostics["jacobian_recomputation_max_abs_difference"] == 0.0
    assert diagnostics["jacobian_n_solves_over_tolerance"] == 0
    assert diagnostics["jacobian_n_solves"] == state.network.num_nodes


# --- the TRF boundary-optimum repair -------------------------------------------


def test_a_failed_trust_region_solve_is_answered_by_the_fallback(
    toy_state: xm.StateContext, monkeypatch
) -> None:
    """The guard, exercised directly.

    ``least_squares(trf)`` cannot terminate at a boundary optimum with ``gtol``
    disabled: its gradient scaling ``sqrt(x - lb)`` vanishes there, the
    trust-radius update divides by zero and the step's SVD raises
    ``ValueError: array must not contain infs or NaNs``. That failure needs the
    real hydraulic model to reproduce, so the raise is injected here and what is
    checked is that the guard catches it and returns the right answer.
    """
    from research_pipeline import nonlinear_estimation as nle

    def always_raises(*args, **kwargs):
        raise ValueError("array must not contain infs or NaNs")

    monkeypatch.setattr(nle, "least_squares", always_raises)
    fit = nle.fit_candidate(
        toy_state.probe,
        node=1,
        candidate_index=0,
        observation=toy_state.probe.response(1, 0.5),
        initial_magnitude=0.0,
        max_magnitude=10.0,
    )
    assert fit.used_bounded_fallback is True
    assert fit.status == nle.BOUNDED_FALLBACK_STATUS
    assert fit.q_hat == pytest.approx(0.5, rel=1e-6)
    assert np.isfinite(fit.objective)


def test_the_fallback_reports_an_anti_correlated_candidate_as_zero(
    toy_state: xm.StateContext,
) -> None:
    """The case the guard exists for: the constrained optimum really is ``q = 0``.

    When ``a_j' y <= 0`` the response is monotone away from the observation, so
    every positive magnitude is worse than none. The endpoint comparison inside
    the fallback is what makes it report exactly zero rather than Brent's nearby
    interior iterate.
    """
    from research_pipeline import nonlinear_estimation as nle

    target = -toy_state.probe.response(1, 0.5)

    def residual(parameters):
        return toy_state.probe.response(1, max(float(parameters[0]), 0.0)) - target

    q_hat, fun, status, _, _ = nle._bounded_fallback(residual, 10.0)
    assert q_hat == 0.0
    assert float(np.linalg.norm(fun)) == pytest.approx(float(np.linalg.norm(target)))
    assert status == nle.BOUNDED_FALLBACK_STATUS


def test_an_ordinary_interior_fit_never_reaches_the_fallback(
    toy_state: xm.StateContext,
) -> None:
    """The guard must rescue the boundary case without touching any other fit."""
    from research_pipeline import nonlinear_estimation as nle

    fit = nle.fit_candidate(
        toy_state.probe,
        node=1,
        candidate_index=0,
        observation=toy_state.probe.response(1, 0.5),
        initial_magnitude=0.4,
        max_magnitude=10.0,
    )
    assert fit.used_bounded_fallback is False
    assert fit.q_hat == pytest.approx(0.5, rel=1e-6)


def test_the_fallback_returns_the_true_bounded_minimum(toy_state: xm.StateContext) -> None:
    """When the optimum is interior but TRF is forced to fail, Brent finds it.

    Exercised directly on the fallback so the comparison is against a known
    answer rather than against whatever TRF happened to produce.
    """
    from research_pipeline import nonlinear_estimation as nle

    target = toy_state.probe.response(1, 0.5)

    def residual(parameters):
        return toy_state.probe.response(1, max(float(parameters[0]), 0.0)) - target

    q_hat, fun, status, message, _ = nle._bounded_fallback(residual, 10.0)
    assert q_hat == pytest.approx(0.5, rel=1e-8)
    # An interior minimum is recovered to about 1e-10 relative -- inside the 1e-9
    # tie tolerance, and the derivative-free route's inherent limit.
    assert float(np.linalg.norm(fun)) / float(np.linalg.norm(target)) < 1e-9
    assert status == nle.BOUNDED_FALLBACK_STATUS


def test_the_repair_cannot_have_moved_any_phase3_fit() -> None:
    """Phase 3 never reached a boundary optimum, so its numbers are untouched.

    Read off the persisted Phase 3 table rather than asserted from memory: every
    fit started strictly above zero, which is the condition under which the guard
    provably never fires.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    path = (
        root
        / "results"
        / "workstreams"
        / "point_estimation_model_validation_v1"
        / "titahi_bay_gloaming_hill_n45_sensors12"
        / "tables"
        / "phase3"
        / "nn0_candidate_fits.csv.gz"
    )
    if not path.is_file():
        pytest.skip("Phase 3 candidate fits not present")
    fits = pd.read_csv(path, usecols=["q_initial", "q_hat", "optimiser_converged"])
    assert int((fits["q_initial"] == 0.0).sum()) == 0
    assert int((fits["q_hat"] == 0.0).sum()) == 0
    assert bool(fits["optimiser_converged"].all())


# --- the relative continuity criterion -----------------------------------------


class _StallingProbe(ToyProbe):
    """A probe whose hydraulic solve fails inside one narrow magnitude band.

    This is what the real solver does: the warm-started ``hybr`` root find stalls
    at isolated magnitudes on a handful of nodes, returns a head field that is
    percent-level wrong on mass balance, and reports a residual that the absolute
    ``1e-3 m^3/s`` tolerance happily accepts because that tolerance exceeds the
    network's entire throughput.
    """

    def __init__(self, coefficients, sensor_nodes, band=(0.40, 0.60)):
        super().__init__(coefficients, sensor_nodes)
        self.band = band

    def full_heads(self, node: int, magnitude: float):
        full, solution = super().full_heads(node, magnitude)
        if self.band[0] <= float(magnitude) <= self.band[1]:
            return full * 1.5, {"converged": False, "residual": 1.4e-5}
        return full, solution


def test_a_percent_level_mass_imbalance_is_detected_by_the_relative_criterion() -> None:
    """The production absolute tolerance accepts it; the relative one does not.

    ``1.4e-5 m^3/s`` is 1.5% of this network's total consumer demand and 70 times
    *inside* the ``1e-3 m^3/s`` tolerance it is judged against. Both readings are
    recorded so the disagreement is visible rather than resolved silently.
    """
    from research_pipeline import nonlinear_estimation as nle

    rng = np.random.default_rng(11)
    probe = _StallingProbe(rng.random((4, 6)) + 0.5, [0, 1, 2, 3])
    fit = nle.fit_candidate(
        probe, node=1, candidate_index=0,
        observation=probe.response(1, 0.5),
        initial_magnitude=0.5, max_magnitude=10.0,
        continuity_scale=9.3e-4,
    )
    assert fit.n_hydraulic_residual_failures == 0  # the absolute criterion sees nothing
    assert fit.n_hydraulic_relative_failures > 0  # the relative one does
    assert fit.hydraulically_acceptable is False
    assert fit.max_relative_continuity == pytest.approx(1.4e-5 / 9.3e-4)


def test_a_fit_that_hits_a_bad_solve_is_re_run_from_a_neutral_start() -> None:
    """The repair: re-fit rather than report an objective built on a bad solve."""
    from research_pipeline import nonlinear_estimation as nle

    rng = np.random.default_rng(11)
    probe = _StallingProbe(rng.random((4, 6)) + 0.5, [0, 1, 2, 3], band=(0.49, 0.51))
    observation = ToyProbe(probe.coefficients, [0, 1, 2, 3]).response(1, 0.8)
    fit = nle._fit_with_retry(
        probe, node=1, candidate_index=0, observation=observation,
        start=0.5, observation_norm=float(np.linalg.norm(observation)),
        max_magnitude=10.0, continuity_scale=9.3e-4, fallback_start=0.0,
    )
    assert fit.refit_attempted is True
    assert fit.refit_answer_kept is True
    assert fit.hydraulically_acceptable is True
    assert fit.q_hat == pytest.approx(0.8, rel=1e-6)


def test_a_clean_fit_is_never_re_run() -> None:
    """The retry must cost nothing on the 99.9% of fits that are already fine."""
    from research_pipeline import nonlinear_estimation as nle

    rng = np.random.default_rng(11)
    probe = ToyProbe(rng.random((4, 6)) + 0.5, [0, 1, 2, 3])
    observation = probe.response(1, 0.8)
    fit = nle._fit_with_retry(
        probe, node=1, candidate_index=0, observation=observation,
        start=0.7, observation_norm=float(np.linalg.norm(observation)),
        max_magnitude=10.0, continuity_scale=9.3e-4, fallback_start=0.0,
    )
    assert fit.refit_attempted is False
    assert fit.hydraulically_acceptable is True


def test_a_corrupt_generating_solve_stops_the_case(toy_state: xm.StateContext) -> None:
    """A bad *observation* would contaminate four cells at once, so it must raise.

    Downstream it would be indistinguishable from an estimator failure, which is
    exactly the attribution error the study's interpretation rules forbid.
    """
    toy_state.probe = _StallingProbe(
        toy_state.probe.coefficients, toy_state.sensors, band=(0.0, 1.0)
    )
    with pytest.raises(RuntimeError, match="continuity residual"):
        xm.generate_clean_observations(toy_state, 4, 0.3)


def test_a_retry_that_also_fails_is_still_reported_as_attempted() -> None:
    """Attempted, not kept.

    When the bad magnitudes form a band rather than a point -- which is what node
    36 does on the real network -- the neutral-start retry lands on a bad solve
    too, the original answer is kept, and the fit stays flagged unacceptable. A
    flag that only marked the *kept* retries would report zero activity on exactly
    the cases that matter most.
    """
    from research_pipeline import nonlinear_estimation as nle

    rng = np.random.default_rng(11)
    # A band covering the whole search range: every magnitude is a bad solve.
    probe = _StallingProbe(rng.random((4, 6)) + 0.5, [0, 1, 2, 3], band=(0.0, 10.0))
    observation = ToyProbe(probe.coefficients, [0, 1, 2, 3]).response(1, 0.8)
    fit = nle._fit_with_retry(
        probe, node=1, candidate_index=0, observation=observation,
        start=0.5, observation_norm=float(np.linalg.norm(observation)),
        max_magnitude=10.0, continuity_scale=9.3e-4, fallback_start=0.0,
    )
    assert fit.refit_attempted is True
    assert fit.hydraulically_acceptable is False


# --- the streaming write contract ------------------------------------------------


def test_work_units_are_emitted_in_the_global_sort_order() -> None:
    """The property that lets the sweep stream to disk without a final sort.

    ``pool.map`` yields in input order, and each unit emits its own rows sorted,
    so if the units themselves are in the global order then appending them in
    arrival order produces a globally sorted file. If this ordering is ever
    changed the streamed table stops being sorted, and a reproduction comparing
    files byte for byte would fail for a reason unrelated to the science.
    """
    from benchmarks.run_point_estimation_matrix import RAW_SORT_KEYS, work_units

    config = xm.MatrixConfig(
        state_ids=("design_02", "base", "design_00"),
        magnitude_fractions=(0.20, 0.05, 0.10),
        n_noise_replicates=3,
    )
    units = work_units(config)
    assert units == sorted(units)
    assert len(units) == 3 * 3 * (1 + 3)
    # The unit key is the leading part of the raw sort key.
    assert RAW_SORT_KEYS[:3] == ("state_id", "magnitude_fraction", "replicate")
    # The clean block precedes its own noisy replicates for each (state, fraction).
    first = [unit for unit in units if unit[0] == "base" and unit[1] == 0.05]
    assert first[0][2] == xm.CLEAN_REPLICATE
    assert [unit[2] for unit in first] == [xm.CLEAN_REPLICATE, 0, 1, 2]


# --- the LARS warm-start guard ---------------------------------------------------


def test_a_lars_warm_start_failure_is_guarded_and_counted() -> None:
    """sklearn's LARS path raises on this network's near-duplicate columns.

    Measured rate on the validated Jacobian: one row in 24,552. The active-set
    refinement is a complete solver on its own, so an empty support is a valid
    start -- but it is a *different* start, and the warm start selects among
    non-unique optima rather than merely accelerating, so the substitution has to
    be counted rather than absorbed.
    """
    from research_pipeline import point_set_estimation as pse

    rng = np.random.default_rng(4)
    A = rng.normal(size=(12, 6))
    A[:, 3] = A[:, 2]  # exactly duplicated columns, the degenerate case
    y = A[:, 0] * 3.0
    config = pse.ScoreConfig(lasso_alpha=1e-9, solver_variant="repaired")

    class _Raising:
        def __init__(self, *args, **kwargs):
            pass

        def fit(self, *args, **kwargs):
            raise ValueError("shapes (12,4) and (3,) not aligned")

    import research_pipeline.point_set_estimation as module

    original = module.LassoLars if hasattr(module, "LassoLars") else None
    diagnostics: dict = {}
    import sklearn.linear_model as sklm

    saved = sklm.LassoLars
    sklm.LassoLars = _Raising
    try:
        coefficients, _ = pse._score_lasso_repaired(A, y[None, :], config, diagnostics=diagnostics)
    finally:
        sklm.LassoLars = saved
        if original is not None:
            module.LassoLars = original

    assert diagnostics["n_warm_start_failures"] == 1
    assert np.all(np.isfinite(coefficients))
    assert np.all(coefficients >= 0.0)
    violation = pse.lasso_kkt_violation(A, y[None, :], coefficients, config.lasso_alpha)
    assert float(violation[0]) <= pse.KKT_TOLERANCE


def test_a_healthy_warm_start_reports_no_failures() -> None:
    from research_pipeline import point_set_estimation as pse

    rng = np.random.default_rng(5)
    A = rng.normal(size=(12, 6))
    y = A[:, 0] * 3.0
    diagnostics: dict = {}
    pse._score_lasso_repaired(
        A, y[None, :], pse.ScoreConfig(lasso_alpha=1e-9, solver_variant="repaired"),
        diagnostics=diagnostics,
    )
    assert diagnostics["n_warm_start_failures"] == 0
