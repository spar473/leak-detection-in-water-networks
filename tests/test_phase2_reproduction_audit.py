from scripts.audit_phase2_reproduction import hydraulic_projection, material_differences


def network(material: str) -> dict:
    return {
        "num_nodes": 2,
        "num_edges": 1,
        "directed": False,
        "nodes": [
            {"id": 0, "type": "Reservoir", "demand": -0.001, "x": 0.0, "y": 0.0},
            {"id": 1, "type": "Junction", "demand": 0.001, "x": 1.0, "y": 0.0},
        ],
        "edges": [
            {
                "source": 0,
                "target": 1,
                "length": 100.0,
                "diameter": 100.0,
                "roughness": 130.0,
                "pipe_id": "P0",
                "material": material,
            }
        ],
        "metadata": {"source_node": 0, "seed": 1, "target_nodes": 2, "population_equivalent": 2},
    }


def test_hydraulic_projection_excludes_nonhydraulic_material_label() -> None:
    left = network("AC")
    right = network("uPVC")

    assert hydraulic_projection(left) == hydraulic_projection(right)
    assert material_differences(left, right) == [
        {
            "edge_index": 0,
            "pipe_id": "P0",
            "authoritative_material": "AC",
            "reproduced_material": "uPVC",
        }
    ]
