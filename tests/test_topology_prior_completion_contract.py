from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, cast

import pandas as pd
import pytest

from scripts.analyse_verified_topology_prior_replication import stable_seed
from scripts.build_topology_prior_completion_supplement import refuse_nonempty

ROOT = Path(__file__).resolve().parents[1]
WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
SUPPLEMENT = WORKSTREAM / "completion_supplement_v3"

REQUIRED_REPORT_SECTIONS = [
    "Executive Summary",
    "Research Questions",
    "Workstream Scope",
    "Frozen Protocol",
    "Protocol Deviations",
    "Formal Optimisation Problems",
    "Solver Validity",
    "Numerical Acceptance Contract",
    "Frozen Replication",
    "Calibration and Model Selection",
    "Experimental Validity",
    "Statistical Evidence",
    "Primary Two-Leak Results",
    "Derived One-Leak Results",
    "Support Spreading and Oversmoothing",
    "Invalidated-Versus-Corrected Comparison",
    "Sensitivity-Matrix Robustness",
    "Result Interpretation",
    "Claim Classification",
    "Limitations",
    "Decision Gates",
    "Final Workstream Decision",
    "Recommended Subsequent Research Direction",
    "Reproduction Instructions",
    "Artifact Manifest",
]

SUPPLEMENTARY_FIGURE_STEMS = {
    "invalidated_corrected_coefficients",
    "parameter_selection_surfaces",
    "size_stratified_effects",
    "representative_topology_overlay",
    "test_failure_diagnostics",
}

MAIN_FIGURE_STEMS = {
    "solver_validity_complete",
    "seed_level_paired_effects_complete",
    "calibration_test_transfer_complete",
    "support_spreading_oversmoothing_complete",
    "corrected_primary_performance_complete",
}


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_final_report_has_the_exact_required_25_section_structure() -> None:
    text = (SUPPLEMENT / "FINAL_WORKSTREAM_REPORT.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## \d+\. (.+)$", text, flags=re.MULTILINE)
    assert headings == REQUIRED_REPORT_SECTIONS
    assert "No Defensible Graph-Prior Benefit" in text
    assert (
        "The corrected frozen replication did not establish a reproducible and "
        "practically meaningful benefit" in text.replace("\n", " ")
    )
    assert "| Issue | Why it matters | Severity |" in text


def test_supplementary_figure_inventory_is_complete() -> None:
    figure_dir = SUPPLEMENT / "figures"
    for stem in MAIN_FIGURE_STEMS | SUPPLEMENTARY_FIGURE_STEMS:
        for suffix in (".png", ".svg"):
            path = figure_dir / f"{stem}{suffix}"
            assert path.is_file()
            assert path.stat().st_size > 10_000
    sensitivity = WORKSTREAM / "sensitivity_matrix_robustness_v2"
    for suffix in (".png", ".svg"):
        path = sensitivity / f"sensitivity_step_convergence{suffix}"
        assert path.is_file()
        assert path.stat().st_size > 10_000


def test_supplement_manifest_generation_covers_and_hashes_every_artifact() -> None:
    manifest = json.loads((SUPPLEMENT / "SUPPLEMENT_MANIFEST.json").read_text())
    assert manifest["protocol_id"] == "numerically_verified_topology_prior_replication_v1"
    assert not manifest["frozen_experiment_outputs_modified"]
    assert not manifest["corrected_test_rerun"]
    assert len(manifest["artifacts"]) == 23
    for relative, expected in manifest["artifacts"].items():
        path = SUPPLEMENT / relative
        assert path.stat().st_size == expected["bytes"]
        assert file_sha256(path) == expected["sha256"]
    source = ROOT / "scripts" / "build_topology_prior_completion_supplement.py"
    assert file_sha256(source) == manifest["source_sha256"]


def test_top_level_manifest_explicitly_covers_the_frozen_contract() -> None:
    manifest = json.loads((WORKSTREAM / "FINAL_REPLICATION_MANIFEST.json").read_text())
    contract = manifest["frozen_contract"]
    assert contract["candidate_spaces"] == ["all_node", "candidate"]
    assert contract["seeds"] == [20260721, 20260722, 20260723, 20260724, 20260725]
    assert len(contract["parameter_grids"]["lambda"]) == 10
    assert contract["parameter_grids"]["lambda"] == contract["parameter_grids"]["gamma"]
    assert contract["networks"]["successful_networks"] == 12
    assert contract["networks"]["failed_upstream_networks_retained"] == 13
    assert not contract["calibration_test_assignments"][
        "test_used_for_selection_or_retuning"
    ]
    assert "completion_supplement" in manifest["authoritative_outputs"]


def test_completion_audit_separates_scientific_completion_from_publication() -> None:
    summary = json.loads((SUPPLEMENT / "COMPLETION_AUDIT.json").read_text())
    rows = pd.read_csv(SUPPLEMENT / "COMPLETION_AUDIT.csv")
    assert summary["scientific_contract_status"] == "passed"
    assert summary["publication_status"] == "pending_external_authorization"
    scientific = rows[rows["protocol_section"].ne("repository")]
    assert bool(cast(Any, scientific["status"]).eq("passed").all())
    publication = rows[rows["protocol_section"].eq("repository")]
    assert bool(
        cast(
            Any,
            cast(Any, publication["status"])
            .eq("pending_external_authorization")
            .all(),
        )
    )


def test_frozen_seed_derivation_is_deterministic_and_composition_sensitive() -> None:
    first = stable_seed(20260718, "two_leak", "candidate", "scenario_noisy")
    second = stable_seed(20260718, "two_leak", "candidate", "scenario_noisy")
    changed = stable_seed(20260718, "two_leak", "candidate", "clean")
    assert first == second
    assert first != changed


def test_completion_builder_refuses_to_overwrite_prior_evidence(tmp_path: Path) -> None:
    output = tmp_path / "completion"
    output.mkdir()
    (output / "prior.txt").write_text("retained evidence")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        refuse_nonempty(output)
