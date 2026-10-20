from __future__ import annotations

import csv
import importlib.util
import subprocess
import sys
import zipfile
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "scripts" / "build_research_compendium.py"
SPEC = importlib.util.spec_from_file_location("build_research_compendium", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_classification_keeps_primary_material_and_summarises_large_workstreams() -> None:
    primary = MODULE.classify_path("results/current/example/raw.csv", 100)
    assert primary.included
    assert primary.archive_path.startswith("06_Experimental_Data_and_Results/")

    large_raw = MODULE.classify_path(
        "results/workstreams/point_estimation_model_validation_v1/run/scores.npy",
        84_000_000,
    )
    assert not large_raw.included
    assert "recover from recorded Git commit" in large_raw.reason

    compact_report = MODULE.classify_path(
        "results/workstreams/point_estimation_model_validation_v1/RESULT_INDEX.md",
        2_000,
    )
    assert compact_report.included


def test_small_text_records_in_unclassified_result_folders_are_kept() -> None:
    # Failure notes and plans are part of the audit trail; omitting them contradicts
    # the compendium's statement that failed experiments stay visible.
    for name in ("execution_error.json", "analysis_plan.json", "PROBE_NOTE.md", "commit_message.txt"):
        decision = MODULE.classify_path(f"results/some_new_review_20261001/{name}", 2_000)
        assert decision.included, name
        assert decision.archive_path == f"06_Experimental_Data_and_Results/results/some_new_review_20261001/{name}"

    # Bulky or binary payloads in the same kind of folder are still omitted and ledgered.
    for path, size in (
        ("results/some_new_review_20261001/records.csv", 5_000_000),
        ("results/some_new_review_20261001/arrays.npy", 2_000),
    ):
        decision = MODULE.classify_path(path, size)
        assert not decision.included, path
        assert decision.category == "omitted_unclassified_result"


def test_report_packages_are_presented_with_report_material() -> None:
    cases = {
        "results/final/report_figures_pass02_20261013/release/FIGURE_PROVENANCE.md": "final/report_figures_pass02_20261013/",
        "results/additional_report_figures/final_report_figures_20261011_stage2_final_v1/manifest.json": (
            "final_report_figures_20261011_stage2_final_v1/"
        ),
        "results/additional_report_figures/report_support_20260928/tables/snr_support.csv": "report_support_20260928/",
    }
    for path, tail in cases.items():
        decision = MODULE.classify_path(path, 2_000)
        assert decision.included, path
        assert decision.category == "report_package"
        assert decision.archive_path.startswith(f"03_Reports_Portfolio_and_Figures/Report_Figure_Packages/{tail}")

    # Genuine research results stay in section 06.
    research = MODULE.classify_path("results/representation/e5/summary.csv", 2_000)
    assert research.archive_path.startswith("06_Experimental_Data_and_Results/results/representation/")


def test_relocated_report_development_records_keep_their_archive_section() -> None:
    decision = MODULE.classify_path(
        "docs/archive/report_development/source_audits/P4P_S34_SOURCE_AUDIT.md",
        60_000,
    )
    assert decision.category == "report_development"
    assert decision.archive_path == (
        "03_Reports_Portfolio_and_Figures/Report_Development_Archive/source_audits/P4P_S34_SOURCE_AUDIT.md"
    )

    inventory = MODULE.classify_path("docs/archive/representation_study/STAGE0_INVENTORY.md", 33_000)
    assert inventory.included
    assert inventory.archive_path.startswith("02_Project_Records_and_Research/docs/archive/")


def test_canvas_submissions_are_identified_by_author() -> None:
    root = "canvas-submissions-spar473/"
    individual = (
        "Sooyoung-Park-ENGSCI700-Literature-Review-Report.pdf",
        "final-ENGSCI700_MidYear_Report_spar473.pdf",
        "final-spar473-ENGSCI700-Final_Research_Report.pdf",
        "ENGSCI700-Final-Report/Declaration/ESB_declaration_filled.pdf",
    )
    for relative in individual:
        decision = MODULE.classify_path(root + relative, 1_000_000)
        assert decision.category == "canvas_submission", relative
        assert decision.archive_path == f"07_Canvas_Submissions/spar473/{relative}"

    # The poster is a joint deliverable and the handbook is course material, not a submission.
    poster = MODULE.classify_path(root + "70_SooyoungPark_TharunPillay.pdf", 1_000_000)
    assert poster.archive_path == "07_Canvas_Submissions/joint_spar473_tpil529/70_SooyoungPark_TharunPillay.pdf"
    handbook = MODULE.classify_path(root + "P4PHandbook2026_ESB.pdf", 1_000_000)
    assert handbook.category == "course_reference"
    assert handbook.archive_path == "07_Canvas_Submissions/course_reference/P4PHandbook2026_ESB.pdf"

    # The figure package is code and stays with the report material.
    code = MODULE.classify_path(root + "report_figures/inputs.py", 3_000)
    assert code.archive_path == "03_Reports_Portfolio_and_Figures/report_figures/inputs.py"

    # A partner's folder is picked up the same way, so their files cannot be silently omitted.
    partner = MODULE.classify_path("canvas-submissions-tpil529/Final_Research_Report.pdf", 1_000_000)
    assert partner.category == "canvas_submission"
    assert partner.archive_path == "07_Canvas_Submissions/tpil529/Final_Research_Report.pdf"


def test_archive_mapping_separates_meeting_records_and_project_administration() -> None:
    decision = MODULE.classify_path(
        "compendium/project-records/meetings/tpil529/P4P-1_meeting-records.pdf",
        1_594_807,
    )
    assert decision.archive_path == (
        "02_Project_Records_and_Research/Curated_Records/meetings/tpil529/"
        "P4P-1_meeting-records.pdf"
    )
    admin = MODULE.classify_path(
        "compendium/project-administration/CANVAS_REQUIREMENTS.md",
        2_000,
    )
    assert admin.archive_path == "01_Project_Administration/CANVAS_REQUIREMENTS.md"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, stdout=subprocess.PIPE)


def test_lfs_payload_is_omitted_using_pointer_declared_size(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    (tmp_path / ".gitattributes").write_text(
        "data/*.bin filter=lfs diff=lfs merge=lfs -text\n",
        encoding="utf-8",
    )
    payload = tmp_path / "data" / "large.bin"
    payload.parent.mkdir()
    payload.write_text(
        "version https://git-lfs.github.com/spec/v1\n"
        "oid sha256:0000000000000000000000000000000000000000000000000000000000000000\n"
        "size 6000000\n",
        encoding="ascii",
    )
    _git(tmp_path, "add", ".")

    decisions = {item.repository_path: item for item in MODULE.collect_decisions(tmp_path)}
    assert not decisions["data/large.bin"].included
    assert decisions["data/large.bin"].size_bytes == 6_000_000
    assert decisions["data/large.bin"].category == "omitted_lfs_payload"


def test_preview_build_writes_manifest_and_omission_ledger(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")

    files = {
        "compendium/README.md": "read me\n",
        "compendium/readme/CONTENT_MAP.md": "map\n",
        "compendium/project-administration/CANVAS_REQUIREMENTS.md": "requirements\n",
        "compendium/project-records/meetings/tpil529/meeting-extract.pdf": "pdf\n",
        "scripts/example.py": "print('ok')\n",
        "data/current/network.json": "{}\n",
        "results/current/summary.csv": "metric,value\na,1\n",
        "results/archive/old.csv": "old\n",
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "fixture")

    output = tmp_path / MODULE.DEFAULT_OUTPUT
    MODULE.build_archive(tmp_path, output)
    assert output.exists()

    prefix = f"{MODULE.ARCHIVE_STEM}/"
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert prefix + "README.md" in names
        assert prefix + "00_READ_ME/FILE_MANIFEST.csv" in names
        assert prefix + "00_READ_ME/OMITTED_FILES.csv" in names
        assert prefix + "01_Project_Administration/CANVAS_REQUIREMENTS.md" in names
        assert prefix + "02_Project_Records_and_Research/Curated_Records/meetings/tpil529/meeting-extract.pdf" in names
        assert prefix + "04_Source_Code_and_Tests/scripts/example.py" in names
        assert prefix + "05_Input_Data_and_Network_Models/data/current/network.json" in names
        omitted = archive.read(prefix + "00_READ_ME/OMITTED_FILES.csv").decode("utf-8")
        rows = list(csv.DictReader(omitted.splitlines()))
        assert any(row["repository_path"] == "results/archive/old.csv" for row in rows)
