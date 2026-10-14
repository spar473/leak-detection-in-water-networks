"""Rebuild only this figure package; fail closed on input drift or mismatches."""

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path

from inputs import HERE, FigureStopped, verify_all
from qa import STEMS, run
from values import build_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--only", nargs="+", choices=STEMS)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(HERE):
        raise ValueError("Output must stay inside report_figures/")
    out.mkdir(parents=True, exist_ok=True)
    verify_all()  # Input changes stop before any export can be overwritten.
    values = build_values(out)
    statuses = {}
    for stem in args.only or STEMS:
        mismatch = values[(values.figure == stem) & (values.status == "MISMATCH")]
        try:
            if len(mismatch):
                raise FigureStopped("; ".join(mismatch.check.tolist()))
            module = importlib.import_module(stem)
            module.build(out)
            statuses[stem] = "BUILT"
        except FigureStopped as e:
            statuses[stem] = "STOPPED: " + str(e)
            print(stem, statuses[stem])
    (out / "build_status.json").write_text(json.dumps(statuses, indent=2), encoding="utf-8", newline="\n")
    from integration import write

    write(out)
    # Check the current captions/snippets together with the current exports.
    qa_results = run(out)
    with (out / "pdf_sha256.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["pdf", "sha256"])
        for stem in STEMS:
            pdf = out / f"{stem}.pdf"
            if pdf.exists():
                writer.writerow([pdf.name, hashlib.sha256(pdf.read_bytes()).hexdigest()])
    manifest = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.iterdir())
        if p.is_file() and p.name != "output_manifest.json"
    }
    (out / "output_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    print("Outputs:", out)
    if any(v.startswith("STOPPED") for v in statuses.values()):
        return 2
    return 0 if all(r["status"] == "OK" for r in qa_results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
