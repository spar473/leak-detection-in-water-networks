#!/usr/bin/env python3
"""Build the curated Project 070 Canvas research compendium.

The repository is larger than Canvas's 2 GB upload limit. This builder keeps
current inputs, maintained code, tests, protocols, and primary result packages,
then retains compact reports/manifests/tables/figures for the largest historical
workstreams. Every omitted tracked path is written to an omission ledger.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Iterable, Sequence

PROJECT_NUMBER = "070"
TEAM_USERNAMES = ("tpil529", "spar473")
ARCHIVE_STEM = f"{PROJECT_NUMBER}_{'_'.join(TEAM_USERNAMES)}-Compendium"
DEFAULT_OUTPUT = f"{ARCHIVE_STEM}.zip"
CANVAS_HARD_LIMIT_BYTES = 2_000_000_000
DEFAULT_UNCOMPRESSED_BUDGET_BYTES = 1_800_000_000
FIXED_ZIP_TIMESTAMP = (2026, 10, 20, 0, 0, 0)

FULL_RESULT_ROOTS = (
    "results/current/",
    "results/representation/",
    "results/candidate_density/",
    "results/workstreams/numerically_verified_topology_prior_replication_v1/",
    "results/workstreams/epanet_",
    "results/workstreams/point_vs_set_estimation_synthesis_figures_v1/",
    "results/next_phase/evaluation_protocol_20260711/",
    "results/next_phase/evaluation_protocol_20260711_py312_audit/",
    "results/next_phase/external_hydraulic_validation_v1",
    "results/next_phase/graph_structured_inverse_v1/",
    "results/next_phase/phase1_publication_figures/",
    "results/next_phase/phase2_publication_figures/",
)

# Report figure and report-support packages are presented in the archive beside the other
# report material, under 03_Reports_Portfolio_and_Figures/Report_Figure_Packages/.
REPORT_PACKAGE_ROOTS = (
    "results/final/",
    "results/additional_report_figures/",
)

# Each student's files as submitted on Canvas. Joint deliverables and course reference
# material in the same folder are identified separately so nothing is mislabelled.
CANVAS_SUBMISSIONS_PREFIX = "canvas-submissions-"  # one folder per UPI, e.g. canvas-submissions-spar473/
CANVAS_SECTION = "07_Canvas_Submissions"
CANVAS_JOINT_FILES = {"70_SooyoungPark_TharunPillay.pdf"}
CANVAS_COURSE_REFERENCE_FILES = {"P4PHandbook2026_ESB.pdf"}
REPORT_FIGURE_CODE_ROOT = "canvas-submissions-spar473/report_figures/"

SUMMARY_ONLY_RESULT_ROOTS = (
    "results/next_phase/node_sensor_density_scaling_v1/",
    "results/next_phase/node_sensor_density_scaling_v1_pilot/",
    "results/next_phase/hydraulic_numerical_stability_v1/",
    "results/next_phase/cross_seed_generalisation_v1/",
    "results/workstreams/point_estimation_model_validation_v1/",
    "results/workstreams/point_vs_set_estimation_v1/",
    "results/workstreams/point_vs_set_estimation_v1_repaired/",
    "results/workstreams/point_vs_set_estimation_v1_errsplit/",
    "results/workstreams/s2_research_final_locked_evaluation_20260907/",
)

HISTORICAL_RESULT_ROOTS = (
    "results/archive/",
    "results/previous_generated/",
)

SUPPORT_SUFFIXES = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".csv",
    ".png",
    ".jpg",
    ".jpeg",
    ".svg",
    ".pdf",
    ".html",
}
SUPPORT_NAME_MARKERS = (
    "readme",
    "index",
    "manifest",
    "report",
    "summary",
    "protocol",
    "closeout",
    "audit",
    "metadata",
    "config",
    "figure",
    "table",
    "result",
    "selection",
    "decision",
    "verification",
)

# Small text records (failure notes, plans, commit messages) in otherwise unclassified
# result folders are part of the audit trail and cost almost nothing to keep.
SMALL_RECORD_SUFFIXES = {".md", ".txt", ".json", ".csv", ".yaml", ".yml"}
SMALL_RECORD_MAX_BYTES = 1_000_000


@dataclass(frozen=True)
class FileDecision:
    repository_path: str
    archive_path: str | None
    size_bytes: int
    category: str
    reason: str

    @property
    def included(self) -> bool:
        return self.archive_path is not None


def _run_git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout.decode("utf-8", errors="strict").strip()


def find_repo_root(start: Path | None = None) -> Path:
    start = (start or Path.cwd()).resolve()
    try:
        return Path(_run_git(start, "rev-parse", "--show-toplevel")).resolve()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise RuntimeError("Run this command from inside the P4P Git repository.") from exc


def tracked_files(repo_root: Path) -> list[str]:
    output = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repo_root,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout
    paths = [item.decode("utf-8") for item in output.split(b"\0") if item]
    return sorted(path.replace(os.sep, "/") for path in paths)


def _starts_with_any(path: str, roots: Sequence[str]) -> bool:
    return any(path.startswith(root) for root in roots)


def _summary_support_file(path: str, size_bytes: int) -> bool:
    pure = PurePosixPath(path)
    suffix = pure.suffix.lower()
    name = pure.name.lower()
    parent_parts = {part.lower() for part in pure.parts[:-1]}
    if suffix not in SUPPORT_SUFFIXES or size_bytes > 10_000_000:
        return False
    if any(marker in name for marker in SUPPORT_NAME_MARKERS):
        return True
    if parent_parts.intersection({"figures", "plots", "tables", "reports"}):
        return True
    # Top-level files inside a large workstream are normally its compact index.
    for root in SUMMARY_ONLY_RESULT_ROOTS:
        if path.startswith(root):
            return len(PurePosixPath(path).parts) <= len(PurePosixPath(root).parts) + 1
    return False


def _archive_path(section: str, repository_path: str) -> str:
    return f"{section}/{repository_path}"


def classify_path(repository_path: str, size_bytes: int) -> FileDecision:
    """Classify one tracked file without reading its contents."""

    path = repository_path.replace("\\", "/")
    pure = PurePosixPath(path)

    if path == "compendium/README.md":
        return FileDecision(path, "README.md", size_bytes, "readme", "compendium root README")
    if path.startswith("compendium/readme/"):
        relative = path.removeprefix("compendium/readme/")
        return FileDecision(
            path,
            f"00_READ_ME/{relative}",
            size_bytes,
            "readme",
            "compendium navigation and replication guidance",
        )
    if path.startswith("compendium/project-administration/"):
        relative = path.removeprefix("compendium/project-administration/")
        return FileDecision(
            path,
            f"01_Project_Administration/{relative}",
            size_bytes,
            "project_administration",
            "Canvas compliance, team/contribution summary, or submission control",
        )
    if path.startswith("compendium/project-records/"):
        relative = path.removeprefix("compendium/project-records/")
        return FileDecision(
            path,
            f"02_Project_Records_and_Research/Curated_Records/{relative}",
            size_bytes,
            "project_record",
            "curated project record with source scope documented beside the file",
        )
    if path.startswith("compendium/"):
        return FileDecision(
            path,
            f"00_READ_ME/{pure.name}",
            size_bytes,
            "readme",
            "compendium navigation and submission control",
        )

    if path == "README.md":
        return FileDecision(
            path,
            "00_READ_ME/REPOSITORY_README.md",
            size_bytes,
            "project_record",
            "repository orientation",
        )

    if path.startswith(REPORT_FIGURE_CODE_ROOT):
        # The final-report figure package is code, so it sits with the report material.
        return FileDecision(
            path,
            "03_Reports_Portfolio_and_Figures/report_figures/" + path.removeprefix(REPORT_FIGURE_CODE_ROOT),
            size_bytes,
            "report",
            "final report figure package (code, input lock, outputs)",
        )
    if path.startswith(CANVAS_SUBMISSIONS_PREFIX) and "/" in path:
        folder, relative = path.split("/", 1)
        upi = folder.removeprefix(CANVAS_SUBMISSIONS_PREFIX)
        if relative in CANVAS_JOINT_FILES:
            return FileDecision(
                path,
                f"{CANVAS_SECTION}/joint_spar473_tpil529/{relative}",
                size_bytes,
                "canvas_submission",
                "joint Canvas submission by spar473 and tpil529",
            )
        if relative in CANVAS_COURSE_REFERENCE_FILES:
            return FileDecision(
                path,
                f"{CANVAS_SECTION}/course_reference/{relative}",
                size_bytes,
                "course_reference",
                "course reference material, not a student submission",
            )
        return FileDecision(
            path,
            f"{CANVAS_SECTION}/{upi}/{relative}",
            size_bytes,
            "canvas_submission",
            f"individual Canvas submission by {upi}",
        )
    if path.startswith("docs/archive/report_development/"):
        relative = path.removeprefix("docs/archive/report_development/")
        return FileDecision(
            path,
            f"03_Reports_Portfolio_and_Figures/Report_Development_Archive/{relative}",
            size_bytes,
            "report_development",
            "retained report-development audit or evidence",
        )
    if path.startswith("docs/reports/"):
        return FileDecision(
            path,
            _archive_path("03_Reports_Portfolio_and_Figures", path),
            size_bytes,
            "report",
            "report and report figure material",
        )
    if path.startswith("docs/"):
        return FileDecision(
            path,
            _archive_path("02_Project_Records_and_Research", path),
            size_bytes,
            "project_record",
            "research record, protocol, closeout, or guide",
        )
    if path.startswith(("mid-year-report/", "report_figures/")):
        return FileDecision(
            path,
            _archive_path("03_Reports_Portfolio_and_Figures", path),
            size_bytes,
            "report",
            "project report, portfolio, or figure source",
        )

    if path.startswith(("forward-model-refined/", "inverse-model/", "scripts/", "tests/", "extensions/")):
        return FileDecision(
            path,
            _archive_path("04_Source_Code_and_Tests", path),
            size_bytes,
            "source_code",
            "maintained or retained code and test material",
        )
    if path in {
        "AGENTS.md",
        "pyproject.toml",
        "requirements.txt",
        "requirements-dev.txt",
        "requirements-lock.txt",
        "requirements.lock.txt",
        "requirements-external-validation.lock.txt",
        ".gitattributes",
        ".gitignore",
    } or path.startswith(".github/"):
        return FileDecision(
            path,
            _archive_path("04_Source_Code_and_Tests/Repository_Configuration", path),
            size_bytes,
            "source_code",
            "environment, CI, or repository configuration",
        )

    if path.startswith("data/"):
        return FileDecision(
            path,
            _archive_path("05_Input_Data_and_Network_Models", path),
            size_bytes,
            "input_data",
            "input dataset, network model, scenario, or provenance",
        )

    if _starts_with_any(path, REPORT_PACKAGE_ROOTS):
        relative = path.removeprefix("results/additional_report_figures/").removeprefix("results/")
        return FileDecision(
            path,
            "03_Reports_Portfolio_and_Figures/Report_Figure_Packages/" + relative,
            size_bytes,
            "report_package",
            "report figure or report-support package included in full",
        )
    if path == "results/README.md" or _starts_with_any(path, FULL_RESULT_ROOTS):
        return FileDecision(
            path,
            _archive_path("06_Experimental_Data_and_Results", path),
            size_bytes,
            "result",
            "current/primary result package included in full",
        )
    if _starts_with_any(path, SUMMARY_ONLY_RESULT_ROOTS):
        if _summary_support_file(path, size_bytes):
            return FileDecision(
                path,
                _archive_path("06_Experimental_Data_and_Results", path),
                size_bytes,
                "result_summary",
                "compact report/manifest/table/figure retained for oversized workstream",
            )
        return FileDecision(
            path,
            None,
            size_bytes,
            "omitted_large_result",
            "bulky raw or duplicate historical evidence; recover from recorded Git commit",
        )
    if _starts_with_any(path, HISTORICAL_RESULT_ROOTS):
        return FileDecision(
            path,
            None,
            size_bytes,
            "omitted_historical_result",
            "superseded or previously generated evidence indexed by current documentation",
        )
    if path.startswith("results/"):
        if _summary_support_file(path, size_bytes):
            return FileDecision(
                path,
                _archive_path("06_Experimental_Data_and_Results", path),
                size_bytes,
                "result_summary",
                "compact result support file",
            )
        if pure.suffix.lower() in SMALL_RECORD_SUFFIXES and size_bytes <= SMALL_RECORD_MAX_BYTES:
            return FileDecision(
                path,
                _archive_path("06_Experimental_Data_and_Results", path),
                size_bytes,
                "result_summary",
                "small text record retained as part of the audit trail",
            )
        return FileDecision(
            path,
            None,
            size_bytes,
            "omitted_unclassified_result",
            "non-primary result payload omitted to preserve the Canvas size budget",
        )

    return FileDecision(
        path,
        None,
        size_bytes,
        "omitted_unclassified",
        "unclassified tracked path; review omission ledger before submission",
    )


def lfs_tracked_files(repo_root: Path, paths: Sequence[str]) -> set[str]:
    if not paths:
        return set()
    request = b"\0".join(path.encode("utf-8") for path in paths) + b"\0"
    result = subprocess.run(
        ["git", "check-attr", "-z", "filter", "--stdin"],
        cwd=repo_root,
        input=request,
        check=True,
        stdout=subprocess.PIPE,
    ).stdout.split(b"\0")
    fields = [field.decode("utf-8") for field in result if field]
    return {
        fields[index]
        for index in range(0, len(fields), 3)
        if index + 2 < len(fields) and fields[index + 2] == "lfs"
    }


def lfs_pointer_declared_size(path: Path) -> int | None:
    if not is_lfs_pointer(path):
        return None
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("size "):
            return int(line.removeprefix("size "))
    raise RuntimeError(f"Malformed Git LFS pointer without a size line: {path}")


def collect_decisions(repo_root: Path, paths: Iterable[str] | None = None) -> list[FileDecision]:
    selected_paths = list(paths) if paths is not None else tracked_files(repo_root)
    lfs_paths = lfs_tracked_files(repo_root, selected_paths)
    decisions: list[FileDecision] = []
    for path in selected_paths:
        source = repo_root / path
        if not source.is_file():
            continue
        declared_size = lfs_pointer_declared_size(source) if path in lfs_paths else None
        effective_size = declared_size if declared_size is not None else source.stat().st_size
        decision = classify_path(path, effective_size)
        if decision.included and path in lfs_paths:
            decision = FileDecision(
                path,
                None,
                effective_size,
                "omitted_lfs_payload",
                "Git LFS payload excluded because the repository's LFS evidence alone exceeds "
                "the Canvas limit; compact derivatives remain included and the payload is "
                "recoverable from Git",
            )
        decisions.append(decision)
    return decisions


def is_lfs_pointer(path: Path) -> bool:
    with path.open("rb") as handle:
        return handle.read(160).startswith(b"version https://git-lfs.github.com/spec/v1")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _csv_bytes(rows: Iterable[Sequence[object]], header: Sequence[str]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def _zip_info(name: str) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, FIXED_ZIP_TIMESTAMP)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o100644 << 16
    return info


def _git_context(repo_root: Path) -> dict[str, str]:
    status = _run_git(repo_root, "status", "--short")
    return {
        "commit": _run_git(repo_root, "rev-parse", "HEAD"),
        "branch": _run_git(repo_root, "branch", "--show-current") or "DETACHED_HEAD",
        "status": status or "clean",
    }


def build_archive(
    repo_root: Path,
    output_path: Path,
    *,
    uncompressed_budget_bytes: int = DEFAULT_UNCOMPRESSED_BUDGET_BYTES,
) -> Path:
    decisions = collect_decisions(repo_root)
    included = sorted((item for item in decisions if item.included), key=lambda item: item.archive_path or "")
    omitted = sorted((item for item in decisions if not item.included), key=lambda item: item.repository_path)

    archive_paths = [item.archive_path for item in included]
    if len(archive_paths) != len(set(archive_paths)):
        raise RuntimeError("Archive path collision detected; review classification rules.")

    total_uncompressed = sum(item.size_bytes for item in included)
    if total_uncompressed > uncompressed_budget_bytes:
        raise RuntimeError(
            f"Selected payload is {total_uncompressed:,} bytes, above the configured "
            f"{uncompressed_budget_bytes:,}-byte uncompressed budget."
        )

    git_context = _git_context(repo_root)
    manifest_rows: list[tuple[object, ...]] = []
    for item in included:
        digest = sha256_file(repo_root / item.repository_path)
        manifest_rows.append(
            (
                item.archive_path,
                item.repository_path,
                item.size_bytes,
                digest,
                item.category,
                item.reason,
            )
        )
    manifest_rows.append(
        (
            "00_READ_ME/FILE_MANIFEST.csv",
            "[generated]",
            "[generated]",
            "SELF_REFERENTIAL_NOT_APPLICABLE",
            "manifest",
            "manifest cannot contain its own stable digest",
        )
    )
    omitted_rows = [
        (item.repository_path, item.size_bytes, item.category, item.reason, git_context["commit"])
        for item in omitted
    ]
    manifest = _csv_bytes(
        manifest_rows,
        ("archive_path", "repository_path", "size_bytes", "sha256", "category", "reason"),
    )
    omission_ledger = _csv_bytes(
        omitted_rows,
        ("repository_path", "size_bytes", "category", "reason", "recovery_commit"),
    )
    build_report = (
        "# Compendium Build Report\n\n"
        f"- Archive stem: `{ARCHIVE_STEM}`\n"
        f"- Git branch: `{git_context['branch']}`\n"
        f"- Git commit: `{git_context['commit']}`\n"
        f"- Git status at build: `{git_context['status']}`\n"
        f"- Included tracked files: {len(included):,}\n"
        f"- Omitted tracked files: {len(omitted):,}\n"
        f"- Selected uncompressed bytes: {total_uncompressed:,}\n"
        f"- Configured uncompressed budget: {uncompressed_budget_bytes:,}\n"
        "- Git LFS payload policy: excluded and recorded in omission ledger\n"
        f"- Canvas hard limit checked after compression: {CANVAS_HARD_LIMIT_BYTES:,} bytes\n"
        "- Submission mode: one joint team compendium; no separate student packages\n"
        "- Git LFS pointer files included: no\n\n"
        "The ZIP is a curated snapshot. Recover omitted tracked evidence from the recorded\n"
        "commit and consult `OMITTED_FILES.csv` for the reason each path was excluded.\n"
    ).encode("utf-8")

    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        prefix=f".{output_path.name}.", suffix=".tmp", dir=output_path.parent, delete=False
    ) as temp_handle:
        temp_path = Path(temp_handle.name)

    prefix = f"{ARCHIVE_STEM}/"
    try:
        with zipfile.ZipFile(temp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for item in included:
                archive.write(
                    repo_root / item.repository_path,
                    arcname=prefix + str(item.archive_path),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=9,
                )
            archive.writestr(_zip_info(prefix + "00_READ_ME/FILE_MANIFEST.csv"), manifest, compresslevel=9)
            archive.writestr(_zip_info(prefix + "00_READ_ME/OMITTED_FILES.csv"), omission_ledger, compresslevel=9)
            archive.writestr(_zip_info(prefix + "00_READ_ME/BUILD_REPORT.md"), build_report, compresslevel=9)

        with zipfile.ZipFile(temp_path, "r") as archive:
            bad_member = archive.testzip()
            if bad_member is not None:
                raise RuntimeError(f"ZIP integrity check failed at {bad_member!r}.")

        archive_size = temp_path.stat().st_size
        if archive_size >= CANVAS_HARD_LIMIT_BYTES:
            raise RuntimeError(
                f"Built archive is {archive_size:,} bytes, not below Canvas's "
                f"{CANVAS_HARD_LIMIT_BYTES:,}-byte limit."
            )
        os.replace(temp_path, output_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    return output_path


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None, help=f"Output ZIP (default: {DEFAULT_OUTPUT})")
    parser.add_argument(
        "--uncompressed-budget-bytes",
        type=int,
        default=DEFAULT_UNCOMPRESSED_BUDGET_BYTES,
        help="Fail before compression when selected files exceed this many bytes.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        repo_root = find_repo_root()
        output = args.output or (repo_root / DEFAULT_OUTPUT)
        built = build_archive(
            repo_root,
            output,
            uncompressed_budget_bytes=args.uncompressed_budget_bytes,
        )
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Built {built} ({built.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
