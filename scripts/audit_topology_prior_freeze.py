#!/usr/bin/env python3
"""Hash the frozen topology-prior inputs without reading corrected test results."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASE3 = ROOT / "results" / "next_phase" / "cross_seed_generalisation_v1"
PHASE4 = ROOT / "results" / "next_phase" / "graph_structured_inverse_v1"
DEFAULT_OUTPUT = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)

CONTRACT_FILES = (
    "docs/archive/frozen_validation/CROSS_SEED_GENERALISATION_PROTOCOL.md",
    "docs/archive/frozen_validation/PHASE3_CLOSEOUT.md",
    "docs/archive/frozen_validation/GRAPH_STRUCTURED_INVERSE_PROTOCOL.md",
    "docs/archive/frozen_validation/PHASE4_CLOSEOUT.md",
    "docs/archive/frozen_validation/RESULT_SCHEMAS.md",
    "docs/REPRODUCTION.md",
    "docs/archive/frozen_validation/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md",
    "scripts/run_phase3_cross_seed_validation.py",
    "scripts/run_phase4_graph_structured_inverse.py",
    "scripts/research_pipeline/graph_structured_inverse.py",
    "scripts/build_phase4_evidence.py",
    "scripts/audit_phase4_reproduction.py",
    "tests/test_graph_structured_inverse.py",
    "requirements-external-validation.lock.txt",
    "requirements-dev.txt",
    "pyproject.toml",
)

LEGACY_EXPECTED_HASHES = {
    "results/next_phase/cross_seed_generalisation_v1/dataset_manifest.csv": (
        "7cc0edc8d7c2d1061d248eefa651636a577bae3a4954777d1bc9738d13ea6cd1"
    ),
    "results/next_phase/cross_seed_generalisation_v1/scenario_manifest.csv": (
        "81dbb19ccff7a3f3e63d777cb15ade99a7d14ba89143e7d2d5c8d9df8780f2d3"
    ),
}

MISSING_PHASE4_MACHINE_OUTPUTS = (
    "protocol_snapshot.json",
    "dataset_manifest.csv",
    "scenario_manifest.csv",
    "phase3_network_manifest.csv",
    "laplacian_manifest.csv",
    "calibration_grid_summary.csv",
    "calibration_selections.csv",
    "calibration_selection_snapshot.json",
    "test_results.csv",
    "one_leak_calibration_grid_summary.csv",
    "one_leak_calibration_selections.csv",
    "one_leak_calibration_selection_snapshot.json",
    "one_leak_test_results.csv",
    "controlled_comparison_summary.csv",
    "paired_graph_comparison.csv",
    "seed_level_graph_comparison.csv",
    "pooled_graph_comparison.csv",
    "phase4_summary.json",
    "reproduction_audit.json",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def classify(path: Path) -> str:
    name = relative(path)
    if name.startswith("results/next_phase/cross_seed_generalisation_v1/datasets/"):
        return "frozen_dataset_input"
    if name.startswith("results/next_phase/cross_seed_generalisation_v1/networks/"):
        return "frozen_network_input"
    if name.startswith("results/next_phase/cross_seed_generalisation_v1/"):
        return "phase3_manifest_or_prior_result"
    if name.startswith("results/next_phase/graph_structured_inverse_v1/"):
        return "invalidated_phase4_artifact"
    if name.startswith("docs/"):
        return "protocol_or_schema"
    if name.startswith("requirements") or name == "pyproject.toml":
        return "environment_contract"
    return "source_code"


def inventory() -> list[Path]:
    paths = set(PHASE3.rglob("*")) | set(PHASE4.rglob("*"))
    paths |= {ROOT / item for item in CONTRACT_FILES}
    return sorted(path for path in paths if path.is_file())


def refuse_existing(*paths: Path) -> None:
    existing = [relative(path) for path in paths if path.exists()]
    if existing:
        raise FileExistsError(f"Refusing to overwrite frozen audit outputs: {existing}")


def package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "freeze_input_manifest.csv"
    audit_path = output / "freeze_audit.json"
    environment_path = output / "environment.json"
    refuse_existing(manifest_path, audit_path, environment_path)

    rows = []
    for path in inventory():
        name = relative(path)
        rows.append(
            {
                "path": name,
                "role": classify(path),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
                "legacy_expected_sha256": LEGACY_EXPECTED_HASHES.get(name, ""),
                "legacy_hash_matches": (
                    ""
                    if name not in LEGACY_EXPECTED_HASHES
                    else str(sha256(path) == LEGACY_EXPECTED_HASHES[name]).lower()
                ),
            }
        )

    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    phase4_missing = [name for name in MISSING_PHASE4_MACHINE_OUTPUTS if not (PHASE4 / name).exists()]
    actual = {row["path"]: row["sha256"] for row in rows}
    audit = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "status": "frozen_before_solver_change_and_corrected_test_access",
        "branch": git("branch", "--show-current"),
        "audit_source_commit": git("rev-parse", "HEAD"),
        "phase4_frozen_parent": "c9320bd6a15d17dca6d21f505f8db74ae90aa6a6",
        "invalidated_implementation_commit": "27ce09c028bbace14d2264b4b4467f042617e5ea",
        "inventory_rows": len(rows),
        "inventory_sha256": sha256(manifest_path),
        "legacy_expected_hashes": LEGACY_EXPECTED_HASHES,
        "actual_committed_input_hashes": {
            path: actual[path] for path in LEGACY_EXPECTED_HASHES
        },
        "legacy_hash_mismatches": [
            path
            for path, expected in LEGACY_EXPECTED_HASHES.items()
            if actual[path] != expected
        ],
        "missing_invalidated_phase4_machine_outputs": phase4_missing,
        "corrected_test_files_read": False,
        "frozen_counts": {
            "successful_sensor_configurations": 40,
            "successful_networks": 12,
            "failed_networks_retained": 13,
            "calibration_two_leak_rows": 520,
            "test_two_leak_rows": 480,
            "seed_count": 5,
        },
    }
    audit_path.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    packages = (
        "numpy",
        "scipy",
        "pandas",
        "networkx",
        "scikit-learn",
        "matplotlib",
        "seaborn",
        "pytest",
        "ruff",
        "pyright",
        "wntr",
    )
    environment = {
        "protocol_id": audit["protocol_id"],
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "operating_system": platform.uname()._asdict(),
        "packages": {name: package_version(name) for name in packages},
        "requirements_lock": relative(ROOT / "requirements-external-validation.lock.txt"),
        "requirements_lock_sha256": sha256(ROOT / "requirements-external-validation.lock.txt"),
    }
    environment_path.write_text(
        json.dumps(environment, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"status": audit["status"], "inventory_rows": len(rows)}, sort_keys=True))


if __name__ == "__main__":
    main()
