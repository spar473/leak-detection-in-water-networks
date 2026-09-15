"""Checksummed inputs, dirty source provenance and atomic run-segment records."""
import importlib.metadata
import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from network_design.localisation_validation import sha256_of

from representation_study.config import CONFIG, PREDECLARATION, ROOT, verify_predeclaration
from representation_study.gates import require


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, payload):
    path = Path(path)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def code_provenance():
    paths = sorted(set((ROOT / "scripts").rglob("*.py")) | set((ROOT / "forward-model-refined").rglob("*.py")))
    hashes = {p.relative_to(ROOT).as_posix(): sha256_of(p) for p in paths if "archive" not in p.parts and "__pycache__" not in p.parts}
    return {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "dirty": bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=ROOT, text=True)),
        "source_sha256": hashes,
    }


def input_hashes(context=None):
    hashes = {PREDECLARATION.relative_to(ROOT).as_posix(): verify_predeclaration()}
    if context is not None:
        study = ROOT / "data/network_design/titahi_bay_gloaming_hill"
        for label, expected in context.upstream_manifests.items():
            directory = study / label
            path = directory / "MANIFEST.json"
            actual = sha256_of(path)
            require(actual == expected, "input_checksum", path=str(path), expected=expected, actual=actual)
            hashes[path.relative_to(ROOT).as_posix()] = actual
            manifest = json.loads(path.read_text(encoding="utf-8"))
            for name, entry in manifest["files"].items():
                # load_context verified every file in these manifests in this run.
                hashes[(directory / name).relative_to(ROOT).as_posix()] = entry["sha256"]
    for p in ROOT.glob("requirements*.txt"):
        hashes[p.relative_to(ROOT).as_posix()] = sha256_of(p)
    return hashes


class RunManifest:
    def __init__(self, output, experiment, truth_arm, inversion_arm, *, workers=1, replicates=(), inputs=None, extra=None):
        verify_predeclaration()
        self.path = Path(output) / "manifest.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.started = time.perf_counter()
        provenance = code_provenance()
        self.data = {
            "schema_version": 1, "PREDECLARATION_COMMIT": None,
            "predeclaration_sha256": CONFIG.predeclaration_sha256,
            "code_commit": provenance["commit"], "code_provenance": provenance,
            "experiment": experiment, "truth_arm": truth_arm, "inversion_arm": inversion_arm,
            "seeds": {"study": CONFIG.study_seed, "linear_ties": CONFIG.linear_tie_seed, "packed": CONFIG.packed_seed},
            "solver_tolerances": {"operational": CONFIG.as_dict()["operational"],
                                  "verification": CONFIG.as_dict()["verification"],
                                  "asserted_each_solve": experiment in {"E1", "E2_precision", "E3_truth"},
                                  "enforcement": "Truth/winner CheckedSolver checks each call; "
                                                 "search CountingSolver checks at construction."},
            "config": CONFIG.as_dict(), "input_sha256": inputs or input_hashes(), "noise_arrays": {},
            "package_versions": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "pandas", "networkx", "matplotlib")},
            "python_version": platform.python_version(), "worker_count": workers,
            "run_segments": [], "gate_results": {}, "status": "running",
            "clarifications": {
                "precision": "Operational precision ratios are reported per case only; they never exclude scoring or stop a run.",
                "determinism": "Scientific columns only; timing and run metadata vary.",
                "commits": "User prohibited commits; declaration and dirty source hashes identify this run.",
                "regression": "User approved original/extracted objectives plus stored predictions; no historical objectives exist.",
                "n_solver_calls_total": (
                    "Calls through the estimator search probe only. Separate winning-fit verifier calls are excluded; "
                    "per-case segment accounting records verification and shared setup/truth calls separately. "
                    "Newton presolve is an initial-head calculation."
                ),
            },
        }
        if self.path.exists():
            previous = json.loads(self.path.read_text(encoding="utf-8"))
            require(previous["predeclaration_sha256"] == CONFIG.predeclaration_sha256, "resume_predeclaration")
            require(previous["experiment"] == experiment and previous["truth_arm"] == truth_arm
                    and previous["inversion_arm"] == inversion_arm, "resume_identity")
            require(previous["status"] != "gate_failed", "resume_failed_gate", previous=previous["gate_results"])
            if previous["status"] != "running":
                for name, expected in previous.get("output_sha256", {}).items():
                    require(sha256_of(self.path.parent / name) == expected, "resume_output_changed", path=name)
            require(previous["code_provenance"]["source_sha256"] == provenance["source_sha256"], "resume_source_changed")
            require(previous["input_sha256"] == self.data["input_sha256"], "resume_input_changed")
            require(previous["package_versions"] == self.data["package_versions"]
                    and previous["python_version"] == self.data["python_version"],
                    "resume_environment_changed",
                    expected_packages=previous["package_versions"],
                    actual_packages=self.data["package_versions"],
                    expected_python=previous["python_version"],
                    actual_python=self.data["python_version"])
            self.data.update(previous)
            self.data["status"] = "running"
            self.data["worker_count"] = workers
        if extra:
            self.data.update(extra)
        self.segment = {"replicates": list(replicates), "commit": provenance["commit"], "worker_count": workers,
                        "started_at": utc_now(), "ended_at": None, "wall_clock_seconds": None, "status": "running"}
        self.data["run_segments"].append(self.segment)
        self.save()

    def save(self):
        write_json(self.path, self.data)

    def finish(self, status="complete", failure=None):
        self.segment.update(ended_at=utc_now(), wall_clock_seconds=time.perf_counter() - self.started, status=status)
        self.data["status"] = status
        if failure is not None:
            self.data["gate_results"][failure.gate] = failure.payload()
        self.data["output_sha256"] = {p.name: sha256_of(p) for p in self.path.parent.glob("*.csv")}
        self.save()
