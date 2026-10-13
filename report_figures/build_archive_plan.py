"""Write a proposal only; never move, remove or rename retained packages."""
# ruff: noqa: E501

import csv
import json
import subprocess

from inputs import HERE, LOCK, ROOT


def main():
    candidates = set((ROOT / "results").glob("final_report_figures_*"))
    candidates.update((ROOT / "results/final").glob("report_poster_figures_*"))
    for name in ["results/previous_generated", "previous_generated", "results/final/report_figures_pass02_20261013"]:
        if (ROOT / name).is_dir():
            candidates.add(ROOT / name)
    paths = sorted(p for p in candidates if p.is_dir())
    references = []
    lines = [
        "# Proposed figure archive plan",
        "",
        "**Proposal only. No folders have been moved, renamed or deleted.**",
        "",
        "Potential destination: results/archive/figures_pre_final/. Preserve each package intact with its manifests and original hashes. "
        "A folder being superseded visually does not mean its retained data, fonts or provenance may be discarded.",
        "",
        "| Folder | Size (MiB) | Files | Current package dependency | References found |",
        "|---|---:|---:|---|---:|",
    ]
    for folder in paths:
        relative = folder.relative_to(ROOT).as_posix()
        files = [p for p in folder.rglob("*") if p.is_file()]
        size = sum(p.stat().st_size for p in files)
        dependent = [k for k, v in LOCK.items() if v["path"].startswith(relative + "/")]
        result = subprocess.run(
            [
                "rg",
                "-l",
                "-F",
                "-g",
                "*.md",
                "-g",
                "*.py",
                "-g",
                "*.tex",
                "-g",
                "*.json",
                "-g",
                "*.ipynb",
                "--glob",
                "!report_figures/_vendor/**",
                "--",
                relative,
                ".",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        refs = []
        for item in result.stdout.splitlines():
            normalized = item.removeprefix(".\\").removeprefix("./").replace("\\", "/")
            if not normalized.startswith(relative + "/") and not normalized.startswith("report_figures/out/"):
                refs.append(normalized)
                references.append(dict(folder=relative, reference=normalized))
        dependency = ", ".join(dependent) if dependent else "No direct input in this package"
        lines.append(f"| `{relative}` | {size / 1024**2:.2f} | {len(files)} | {dependency} | {len(refs)} |")
        lines += []
    lines += [
        "",
        "## References and conditions",
        "",
        "archive_references.csv contains every literal-path reference found in Markdown, Python, TeX, JSON and notebooks outside each candidate folder. "
        "Self-references are excluded. Dynamic or backslash-constructed paths can escape this scan; review the original manifests before any move.",
        "",
        "Do not move packages listed as direct dependencies while using this figure package. The corrected four-figure package supplies retained CSVs and Times fonts; the A4 package supplies the error, cohort and subset CSVs. "
        "Moving either would break the hash-checked runtime paths. Authority manifests also remain runtime dependencies.",
        "",
        "The pass02 package was untracked at task start and must remain untouched without a separate user decision. Its source manifest is a retained authority dependency, even though the network drawing reads original network files directly.",
        "",
        "results/previous_generated is a broad research archive, not solely a figure folder. Only identify genuinely superseded generated graphics inside it for a later move; keep data, protocols and frozen numerical packages at their established paths.",
        "",
        "The report-support package contains numerical tables and active source dependencies; do not archive that whole package as obsolete graphics. Its old rendered figures can be reviewed separately.",
        "",
        "Before any approved move: inventory inbound references, preserve a path-compatible alias or update approved consumers, reverify hashes, and record the move separately. This plan authorizes none of those actions.",
    ]
    (HERE / "ARCHIVE_PLAN.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    with (HERE / "archive_references.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["folder", "reference"], lineterminator='\n')
        writer.writeheader()
        writer.writerows(references)
    print(json.dumps(dict(folders=len(paths), references=len(references))))


if __name__ == "__main__":
    main()
