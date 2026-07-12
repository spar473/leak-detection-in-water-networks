from scripts.build_phase2_publication_figures import SIZES, load_data, method_attempt_table


def test_phase2_publication_inputs_cover_every_controlled_case() -> None:
    data = load_data()

    assert tuple(sorted(data["attempts"]["network_size"].astype(int).unique())) == SIZES
    assert data["attempts"].groupby("network_size").size().tolist() == [11] * 7
    assert len(data["epanet_original"]) == 33
    assert len(data["epanet_full"]) == 77
    assert data["epanet_full"]["epanet_primary_converged"].astype(bool).all()


def test_phase2_publication_method_map_is_exactly_paired() -> None:
    data = load_data()
    methods = method_attempt_table(data)

    assert methods.groupby("method").size().to_dict() == {
        "Flow-derived start": 77,
        "Frozen zero start": 77,
        "MINPACK scaling": 77,
        "TRF least squares": 77,
    }
    assert methods.groupby(["method", "attempt_id"]).size().eq(1).all()
