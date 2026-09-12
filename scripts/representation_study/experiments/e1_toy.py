"""The predeclared ring-network method gate, with deterministic sensor selection."""
from itertools import combinations

import numpy as np
from core.sensitivity import SensitivityAnalyzer
from network_design.build_sensitivity_validation import make_presolve
from network_design.localisation_validation import CandidateEquivalence, location_distance_matrices
from research_pipeline.model_validation import column_cosines

from representation_study.arms import Case
from representation_study.config import CONFIG, verify_predeclaration
from representation_study.gates import GateFailure, e1_method, require
from representation_study.grid import run_grid
from representation_study.manifest import RunManifest
from representation_study.noise import array_hash
from representation_study.probes import toy_probe
from representation_study.results import ResultWriter


class NoNoise:
    def __init__(self, sensors):
        self.sensors = sensors

    def vector(self, case, sigma, replicate):
        require(sigma == 0 and replicate == -1, "toy_noise")
        return np.zeros(self.sensors)


def run(output):
    verify_predeclaration()
    manifest = RunManifest(output, "E1", "toy", "toy", replicates=[-1],
                           extra={"gate_tolerance_profile": "verification"})
    try:
        candidates = list(CONFIG.toy_candidates)
        all_probe, arm = toy_probe(candidates, profile="verification")
        analyzer = SensitivityAnalyzer(all_probe.solver, epsilon=CONFIG.epsilon,
                                       method=CONFIG.finite_difference_method, presolve=make_presolve(arm))
        full_matrix = analyzer.compute_A(all_probe.demands, sensor_nodes=candidates, leak_nodes=candidates)["A"]
        sensors = None
        selection_diagnostics = []
        for pair in combinations(candidates, 2):
            matrix = full_matrix[[candidates.index(n) for n in pair]]
            cosines = column_cosines(matrix, list(range(len(candidates))))
            max_cos = float(np.max(np.abs(cosines[np.triu_indices(len(candidates), 1)])))
            selection_diagnostics.append({"sensors": list(pair), "max_abs_cosine": max_cos})
            if max_cos < 1.0 - CONFIG.sensor_cosine_margin:
                sensors = pair
                break
        manifest.data["gate_results"]["e1_sensors"] = require(sensors is not None, "e1_sensors", tried=selection_diagnostics)
        truth, _ = toy_probe(sensors, profile="verification")
        inverse, _ = toy_probe(sensors, profile="verification")
        ids = tuple(str(n) for n in candidates)
        equivalence = CandidateEquivalence.from_records(list(ids), list(ids))
        import networkx as nx
        graph = nx.Graph()
        for i, (a, b) in enumerate(arm.network.edges):
            graph.add_edge(str(a), str(b), weight=float(arm.network.params["length"][i]))
        hop, distance = location_distance_matrices(graph, ids)
        cases = [Case(0, 0, str(node), i, fraction, i * 3 + f)
                 for i, node in enumerate(candidates) for f, fraction in enumerate(CONFIG.toy_magnitudes)]
        manifest.data.update(sensors=list(sensors), sensor_selection=selection_diagnostics,
                             total_consumption_m3s=float(np.sum(truth.demands[1:])),
                             sensitivity_sha256=array_hash(matrix), sensitivity_shape=list(matrix.shape))
        manifest.save()
        with ResultWriter(output / "case_results.csv") as writer:
            for row in run_grid(truth, inverse, cases, NoNoise(len(sensors)), truth_candidates=candidates,
                                candidates=candidates, candidate_ids=ids, matrix=matrix, raw_matrix=matrix,
                                equivalence=equivalence, conditions=[(0.0, -1)], experiment="E1",
                                truth_arm="toy", inversion_arm="toy", hop=hop, distance=distance,
                                solver_tolerance_profile="verification", completed=writer.keys):
                writer.append(row)
            # Normalize persisted booleans/numbers before the gate on a resumed run.
            normalized = [{**r, "exact_location_correct": str(r["exact_location_correct"]).lower() == "true",
                           "relative_magnitude_error": float(r["relative_magnitude_error"])} for r in writer.rows]
            manifest.data["noise_arrays"] = {
                f"{r['case_id']}|0|-1": {"sha256": r["noise_sha256"], "dtype": "<f8", "shape": [len(sensors)]}
                for r in writer.rows
            }
            manifest.data["gate_results"]["e1_method"] = e1_method(normalized)
        manifest.data["solver_calls"] = {"matrix_and_sensor_selection": all_probe.solver.n_solver_calls_total,
                                         "truth": truth.solver.n_solver_calls_total,
                                         "inversion_including_baseline": inverse.solver.n_solver_calls_total}
        manifest.finish()
        return manifest.data
    except GateFailure as failure:
        manifest.finish("gate_failed", failure)
        raise
    except BaseException:
        manifest.finish("interrupted")
        raise
