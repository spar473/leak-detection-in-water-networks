"""Checksum-verified retained noise and the declared exploratory continuity test."""
import csv
import hashlib
import json

import numpy as np
from network_design.localisation_validation import sha256_of
from research_pipeline.packed_comparison import extra_noise_vector

from representation_study.config import CONFIG, ROOT
from representation_study.gates import require

EVIDENCE = ROOT / "data/network_design/titahi_bay_gloaming_hill/localisation_validation"
PACKAGE = ROOT / "results/final/nonlinear_vs_linear_packed_network"


def array_hash(vector):
    return hashlib.sha256(np.asarray(vector, dtype="<f8").tobytes(order="C")).hexdigest()


class NoiseBank:
    def __init__(self):
        self.inputs = {}
        package_manifest = json.loads((PACKAGE / "MANIFEST.json").read_text(encoding="utf-8"))
        self.inputs[(PACKAGE / "MANIFEST.json").relative_to(ROOT).as_posix()] = sha256_of(PACKAGE / "MANIFEST.json")
        for name in ("RUN_METADATA.json", "tables/case_results.csv"):
            self._verify(PACKAGE / name, package_manifest["files"][name]["sha256"])
        metadata = json.loads((PACKAGE / "RUN_METADATA.json").read_text(encoding="utf-8"))
        require(metadata["seed"] == CONFIG.packed_seed, "noise_seed")
        for name, key in (("noise_realizations.npy", "noise_realizations"), ("truth_observations.npz", "truth_observations"),
                          ("MANIFEST.json", "localisation_manifest")):
            self._verify(EVIDENCE / name, metadata["upstream"][key])
        self.retained = np.load(EVIDENCE / "noise_realizations.npy", mmap_mode="r", allow_pickle=False)
        with np.load(EVIDENCE / "truth_observations.npz", allow_pickle=False) as source:
            self.clean = source["clean_residuals"]
            self.state_ids = source["state_ids"].astype(int).tolist()
        self.hashes = {}
        with (PACKAGE / "tables/case_results.csv").open(newline="", encoding="utf-8") as f:
            old_rows = list(csv.DictReader(f))
        count, maximum, failures, unique = 0, 0.0, 0, set()
        for row in old_rows:
            sigma = float(row["noise_sd_mm"])
            if sigma in (0.0, CONFIG.retained_noise_mm):
                continue
            state, scenario, replicate = int(row["state_id"]), int(row["scenario_index"]), int(row["noise_replicate"])
            position = self.state_ids.index(state)
            vector = extra_noise_vector(state, scenario, replicate, sigma, len(CONFIG.sensor_ids))
            norm = float(np.linalg.norm(self.clean[position, scenario] + vector))
            expected = float(row["observation_norm_m"])
            error = abs(norm - expected) / abs(expected) if expected else (0.0 if norm == 0 else float("inf"))
            count += 1
            maximum = max(maximum, error)
            failures += int(error > CONFIG.continuity_rtol)
            unique.add((state, scenario, replicate, sigma))
        expected_count = len(metadata["states"]) * self.clean.shape[1] * metadata["noise_replicates"] * 4
        require(len(unique) == expected_count and count == expected_count * 2, "noise_continuity_coverage", count=count)
        self.continuity = {"rows_checked": count, "unique_observations": len(unique), "failures": failures,
                           "maximum_relative_error": maximum, "threshold": CONFIG.continuity_rtol,
                           "classification": "matches_packed_package" if failures == 0 else "new_draws_supersede_exploratory_package"}

    def _verify(self, path, expected):
        actual = sha256_of(path)
        require(actual == expected, "noise_checksum", path=str(path), expected=expected, actual=actual)
        self.inputs[path.relative_to(ROOT).as_posix()] = actual

    def vector(self, case, sigma, replicate):
        require(sigma in CONFIG.noise_mm, "noise_level", sigma=sigma)
        require((sigma == 0 and replicate == -1) or (sigma != 0 and 0 <= replicate < CONFIG.replicates),
                "noise_replicate", sigma=sigma, replicate=replicate)
        if sigma == 0:
            vector = np.zeros(len(CONFIG.sensor_ids), dtype=float)
        elif sigma == CONFIG.retained_noise_mm:
            position = self.state_ids.index(case.state)
            vector = np.asarray(self.retained[position, replicate, case.source_scenario], dtype=float).copy()
        else:
            vector = extra_noise_vector(case.state, case.source_scenario, replicate, sigma, len(CONFIG.sensor_ids))
        key = f"{case.case_id}|{sigma:g}|{replicate}"
        self.hashes[key] = {"sha256": array_hash(vector), "dtype": "<f8", "shape": [len(vector)],
                            "source_scenario": case.source_scenario}
        return vector
