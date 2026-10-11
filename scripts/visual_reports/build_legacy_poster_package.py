"""Rebuild approved legacy-style figures from retained plotted CSVs.

Default is render-only. Fresh computations require explicit --compute and a
new output; the independent EPANET step requires --epanet-python.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main():
    from scripts.visual_reports.legacy_poster_package.common import write_json
    from scripts.visual_reports.legacy_poster_package.delivery import finalize
    from scripts.visual_reports.legacy_poster_package.evidence import prepare
    from scripts.visual_reports.legacy_poster_package.qa import verify
    from scripts.visual_reports.legacy_poster_package.render import render_all

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compute", action="store_true", help="Only the three approved computations in a NEW output directory")
    parser.add_argument("--epanet-python", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT / "results"):
        parser.error("output must be a named package inside repository results")
    if args.compute:
        if out.exists():
            parser.error("fresh computation output already exists")
        if not args.epanet_python:
            parser.error("--compute requires isolated --epanet-python")
        out.mkdir(parents=True)
        command = (
            "from pathlib import Path; from scripts.visual_reports.legacy_poster_package.epanet import "
            "validate; validate(Path(__import__('sys').argv[1]))"
        )
        subprocess.run([str(args.epanet_python.resolve()), "-c", command, str(out)], cwd=ROOT, check=True)
        prepare(out)
    elif not (out / "05_plotted_data").exists():
        parser.error("render-only requires a completed plotted-data package")
    render_all(out)
    checks = verify(out)
    write_json(out / "07_metadata/last_render.json", {"data_only": not args.compute, "checks": len(checks)})
    if (out / "MANIFEST.json").exists():
        finalize(out)


if __name__ == "__main__":
    main()
