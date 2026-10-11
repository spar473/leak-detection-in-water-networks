"""Independent Exact/EPANET validation in the external-validation environment.

Use EPANET 2.2's actual HW and LPS conversion constants, not rounded 10.667.
Authoritative upstream: github.com/OpenWaterAnalytics/EPANET/tree/v2.2/src
hydcoeffs.c resistcoeff; types.h MperFT, LPSperCFS.
"""

from __future__ import annotations

import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .common import EXACT, ROOT, environment, sha256, write_json

EXPONENT = 1.852
DIAMETER_EXPONENT = 4.871
SI_HW = 4.727 * 0.3048**DIAMETER_EXPONENT / 0.028317**EXPONENT
RESISTANCE_RTOL = 1e-10


def resistance(length_m, diameter_m, roughness):
    return SI_HW * np.asarray(length_m) / (np.asarray(roughness) ** EXPONENT * np.asarray(diameter_m) ** DIAMETER_EXPONENT)


def validate(out: Path):
    import wntr
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json
    from wntr.epanet.toolkit import ENepanet

    folder = out / "computations/epanet_179"
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    path = EXACT / "exact_reduced_network.json"
    data = json.loads(path.read_text())
    assert data["solver_resistance_mode"] == "explicit_equivalent_hazen_williams_r_si"
    assert len(data["nodes"]) == 179 and len(data["edges"]) == 259
    source = int(data["metadata"]["source_node"])
    r_exact = np.array([e["equivalent_hazen_williams_r_si"] for e in data["edges"]])
    lengths = np.array([e["length"] for e in data["edges"]])
    roughness = np.array([e["roughness"] for e in data["edges"]])
    diameters = (SI_HW * lengths / (roughness**EXPONENT * r_exact)) ** (1 / DIAMETER_EXPONENT)
    config = {
        "network": path.relative_to(ROOT).as_posix(),
        "network_sha256": sha256(path),
        "state": 0,
        "demand_source": "frozen JSON metadata.demands_are_state=0 and node demands",
        "resistance_rtol": RESISTANCE_RTOL,
        "SI_HW_coefficient": SI_HW,
        "coefficient_derivation": "4.727 * 0.3048**4.871 / 0.028317**1.852",
        "parameter_role": "Synthetic equivalent diameters preserve authoritative link resistance; not physical diameters.",
        "units": "INP LPS; SI metres and m3/s; exported diameters in mm",
        "head_reference": "Reservoir 0 m, all junction elevations 0 m; plot H_source-H_node",
        "flow_orientation": "JSON source->target; Q_EPANET=-Q_local",
        "equation_sources": [
            "https://github.com/OpenWaterAnalytics/EPANET/blob/v2.2/src/hydcoeffs.c",
            "https://github.com/OpenWaterAnalytics/EPANET/blob/v2.2/src/types.h",
        ],
        "local_root_tolerance": 1e-12,
        "epanet_accuracy": 1e-8,
        "epanet_trials": 1000,
        "environment": environment(),
    }
    write_json(folder / "run_config.json", config)
    # Explicit high-precision INP avoids lossy default WNTR number formatting.
    lines = ["[TITLE]", "Independent matched-equation Exact 179 baseline", "[JUNCTIONS]"]
    for n in data["nodes"]:
        if n["id"] != source:
            lines.append(f"N{n['id']} 0 {float(n['demand']) * 1000:.17g}")
    lines += ["[RESERVOIRS]", f"N{source} 0", "[PIPES]"]
    for i, e in enumerate(data["edges"]):
        lines.append(f"P{i} N{e['source']} N{e['target']} {lengths[i]:.17g} {diameters[i] * 1000:.17g} {roughness[i]:.17g} 0 OPEN")
    lines += [
        "[OPTIONS]",
        "UNITS LPS",
        "HEADLOSS H-W",
        "DEMAND MODEL DDA",
        "ACCURACY 0.00000001",
        "TRIALS 1000",
        "[TIMES]",
        "DURATION 0",
        "[REPORT]",
        "STATUS FULL",
        "SUMMARY YES",
        "[END]",
    ]
    inp = folder / "exact_179.inp"
    inp.write_text("\n".join(lines) + "\n", encoding="ascii")
    model = wntr.network.WaterNetworkModel(str(inp))
    rt = []
    for i, e in enumerate(data["edges"]):
        link = model.get_link(f"P{i}")
        reconstructed = float(resistance(link.length, link.diameter, link.roughness))
        rt.append(
            {
                "pipe_index": i,
                "source": e["source"],
                "target": e["target"],
                "r_exact": r_exact[i],
                "length_m": link.length,
                "equivalent_diameter_m": link.diameter,
                "roughness_c": link.roughness,
                "r_epanet_after_import": reconstructed,
                "absolute_difference": abs(reconstructed - r_exact[i]),
                "relative_difference": abs(reconstructed / r_exact[i] - 1),
            }
        )
    pd.DataFrame(rt).to_csv(folder / "resistance_preservation.csv", index=False, float_format="%.17g")
    maximum = max(row["relative_difference"] for row in rt)
    write_json(
        folder / "resistance_gate.json",
        {"passed": maximum <= RESISTANCE_RTOL, "max_relative_difference": maximum, "rtol": RESISTANCE_RTOL, "n_links": len(rt)},
    )
    if maximum > RESISTANCE_RTOL:
        raise RuntimeError("resistance gate failed before hydraulic comparison")

    # Verify the values in EPANET's parser too, then retain double toolkit outputs.
    engine = ENepanet(version=2.2)
    engine.ENopen(str(inp), str(folder / "epanet.rpt"), str(folder / "epanet.bin"))
    imported = []
    try:
        for i in range(259):
            idx = engine.ENgetlinkindex(f"P{i}")
            diameter_m = engine.ENgetlinkvalue(idx, 0) / 1000
            length_m = engine.ENgetlinkvalue(idx, 1)
            c = engine.ENgetlinkvalue(idx, 2)
            r = float(resistance(length_m, diameter_m, c))
            imported.append({"pipe_index": i, "r_exact": r_exact[i], "r_epanet_toolkit": r, "relative_difference": abs(r / r_exact[i] - 1)})
        pd.DataFrame(imported).to_csv(folder / "toolkit_resistance_preservation.csv", index=False, float_format="%.17g")
        assert max(row["relative_difference"] for row in imported) <= RESISTANCE_RTOL
        engine.ENopenH()
        engine.ENinitH(0)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            engine.ENrunH()
            warning_code = int(engine.errcode)
        heads = np.array([engine.ENgetnodevalue(engine.ENgetnodeindex(f"N{n['id']}"), 10) for n in data["nodes"]])
        demands = np.array([engine.ENgetnodevalue(engine.ENgetnodeindex(f"N{n['id']}"), 9) / 1000 for n in data["nodes"]])
        flows = np.array([engine.ENgetlinkvalue(engine.ENgetlinkindex(f"P{i}"), 8) / 1000 for i in range(259)])
        engine.ENcloseH()
    finally:
        engine.ENclose()
    net = load_network_from_json(path)
    with warnings.catch_warnings(record=True) as local_warnings:
        solver = HydraulicSolver(net, root_tolerance=1e-12, max_iterations=1000)
        local = solver.solve()
    assert np.array_equal(solver.r, r_exact)
    h_ep = heads[source] - heads
    q_local = -np.asarray(local["flows"])
    h_local = np.asarray(local["heads"])
    node_table = pd.DataFrame(
        {"kind": "head", "identity": [n["id"] for n in data["nodes"]], "local_value": h_local, "epanet_value": h_ep, "unit": "m"}
    )
    pipe_table = pd.DataFrame(
        {"kind": "flow", "identity": range(259), "local_value": q_local * 1000, "epanet_value": flows * 1000, "unit": "L/s"}
    )
    pd.concat([node_table, pipe_table]).to_csv(folder / "comparison.csv", index=False, float_format="%.17g")
    B = net.get_incidence_matrix().toarray()
    balanced = np.asarray(local["balanced_demands"])
    head_error = np.abs(h_local - h_ep)
    flow_error = np.abs(q_local - flows)
    active = np.abs(flows) > max(1e-8, 1e-4 * np.max(np.abs(flows)))
    metrics = {
        "head_normalised_mae_percent": 100 * head_error.mean() / max(np.max(np.abs(h_ep)), 1e-15),
        "head_normalised_max_error": head_error.max() / max(np.max(np.abs(h_ep)), 1e-15),
        "flow_normalised_l1_percent": 100 * flow_error.sum() / max(np.abs(flows).sum(), 1e-15),
        "local_continuity_m3s": np.max(np.abs(B @ np.asarray(local["flows"]) - balanced)),
        "epanet_continuity_m3s": np.max(np.abs(B @ flows + balanced)),
        "source_supply_abs_error_m3s": abs(demands[source] - balanced[source]),
        "active_direction_agreement": float(np.mean(np.sign(q_local[active]) == np.sign(flows[active]))),
        "n_nodes": len(heads),
        "n_links": len(flows),
        "resistance_max_relative_error": maximum,
        "local_converged_flag": bool(local["converged"]),
        "local_message": local["message"],
        "epanet_warning_code": warning_code,
        "epanet_warnings": [str(w.message) for w in caught],
        "local_warnings": [str(w.message) for w in local_warnings],
    }
    gates = {
        "resistance": maximum <= RESISTANCE_RTOL,
        "inventory": len(heads) == 179 and len(flows) == 259,
        "finite": bool(np.isfinite(np.r_[h_local, h_ep, q_local, flows, demands]).all()),
        "local_converged": bool(local["converged"]),
        "epanet_no_warning": warning_code == 0,
        "local_continuity": metrics["local_continuity_m3s"] <= 1e-8,
        "epanet_continuity": metrics["epanet_continuity_m3s"] <= 1e-8,
        "source_supply": metrics["source_supply_abs_error_m3s"] <= 1e-8,
        "head_mae": metrics["head_normalised_mae_percent"] <= 1,
        "head_max": metrics["head_normalised_max_error"] <= 0.02,
        "flow_l1": metrics["flow_normalised_l1_percent"] <= 1,
        "active_direction": metrics["active_direction_agreement"] == 1,
    }
    write_json(
        folder / "validation_summary.json",
        {
            "metrics": metrics,
            "gates": gates,
            "all_gates_passed": all(gates.values()),
            "elapsed_seconds": time.perf_counter() - started,
            "warning_interpretation": "Source-zero/elevation-zero algebraic comparison; negative-pressure warnings, if present, are "
            "retained and are not physical pressure validation.",
        },
    )
    print(json.dumps({"epanet_179": metrics, "gates": gates}, default=str), flush=True)
