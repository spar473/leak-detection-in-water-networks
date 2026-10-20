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


def test_archive_mapping_separates_meeting_records_from_individual_submissions() -> None:
    decision = MODULE.classify_path(
        "compendium/project-records/meetings/tpil529/P4P-1_meeting-records.pdf",
        1_594_807,
    )
    assert decision.archive_path == (
        "02_Project_Records_and_Research/Curated_Records/meetings/tpil529/"
        "P4P-1_meeting-records.pdf"
    )


def test_submission_preflight_requires_both_students(tmp_path: Path) -> None:
    for user in MODULE.TEAM_USERS:
        root = tmp_path / "compendium" / "individual-submissions" / user
        root.mkdir(parents=True)
        (root / "README.md").write_text("placeholder\n", encoding="utf-8")

    submissions = MODULE.validate_individual_submissions(tmp_path)
    assert submissions == {"tpil529": [], "spar473": []}

    (tmp_path / "compendium" / "individual-submissions" / "tpil529" / "P4P-1.pdf").write_bytes(b"pdf")
    submissions = MODULE.validate_individual_submissions(tmp_path)
    assert [path.name for path in submissions["tpil529"]] == ["P4P-1.pdf"]
    assert submissions["spar473"] == []

    meeting_record = tmp_path / "compendium" / "project-records" / "meetings" / "tpil529"
    meeting_record.mkdir(parents=True)
    (meeting_record / "meeting-extract.pdf").write_bytes(b"pdf")
    (tmp_path / "compendium" / "individual-submissions" / "tpil529" / "P4P-1.pdf").unlink()
    submissions = MODULE.validate_individual_submissions(tmp_path)
    assert submissions["tpil529"] == []


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, stdout=subprocess.PIPE)


def test_preview_build_writes_manifest_and_omission_ledger(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")

    files = {
        "compendium/README.md": "read me\n",
        "compendium/CONTENT_MAP.md": "map\n",
        "compendium/individual-submissions/tpil529/P4P-1.pdf": "pdf\n",
        "compendium/individual-submissions/spar473/README.md": "missing\n",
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
    MODULE.build_archive(
        tmp_path,
        output,
        allow_incomplete_individual_submissions=True,
        allow_lfs_pointers=True,
    )
    assert output.exists()

    prefix = f"{MODULE.ARCHIVE_STEM}/"
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert prefix + "README.md" in names
        assert prefix + "00_READ_ME/FILE_MANIFEST.csv" in names
        assert prefix + "00_READ_ME/OMITTED_FILES.csv" in names
        assert prefix + "04_Source_Code_and_Tests/scripts/example.py" in names
        assert prefix + "05_Input_Data_and_Network_Models/data/current/network.json" in names
        omitted = archive.read(prefix + "00_READ_ME/OMITTED_FILES.csv").decode("utf-8")
        rows = list(csv.DictReader(omitted.splitlines()))
        assert any(row["repository_path"] == "results/archive/old.csv" for row in rows)
