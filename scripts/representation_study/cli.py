"""Run only the authorized representation-study stages; no publication actions."""
import argparse
import json
import os
from pathlib import Path

from representation_study.config import ROOT

# Keep import-time plotting caches inside the workspace, also in child workers.
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".pytest_cache/matplotlib"))
os.environ.setdefault("MPLBACKEND", "Agg")

from representation_study.gates import GateFailure  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=("e1", "e2-precision", "e2"))
    parser.add_argument("--replicates", type=int, default=1)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--output-root", type=Path, default=ROOT / "results/representation")
    args = parser.parse_args()
    output_root = args.output_root.resolve()
    for forbidden in ("data", "results/final", "results/current", "results/workstreams", "results/next_phase", "results/archive"):
        if output_root.is_relative_to(ROOT / forbidden):
            parser.error(f"protected output path: {output_root}")
    try:
        if args.experiment == "e1":
            from representation_study.experiments.e1_toy import run
            result = run(output_root / "E1_toy_verification")
        elif args.experiment == "e2-precision":
            from representation_study.arms import study_context
            from representation_study.experiments.e2_same_network import require_e1
            from representation_study.manifest import RunManifest, input_hashes
            from representation_study.precision import run as run_precision
            context = study_context()
            output = output_root / "E2"
            manifest = RunManifest(output, "E2_precision", "exact_reduced", "exact_reduced",
                                   inputs={**input_hashes(context), **require_e1(output)})
            try:
                run_precision(context, output, manifest)
                manifest.finish("precision_complete")
            except GateFailure as failure:
                manifest.finish("gate_failed", failure)
                raise
            except BaseException:
                manifest.finish("interrupted")
                raise
            result = manifest.data
        else:
            from representation_study.experiments.e2_same_network import run
            result = run(output_root / "E2_pilot", replicates=args.replicates, workers=args.workers,
                         precision_only=args.experiment == "e2-precision", precision_output=output_root / "E2")
        print(json.dumps({"status": result["status"], "gates": result["gate_results"]}, indent=2))
        return 0
    except GateFailure as failure:
        print(json.dumps(failure.payload(), indent=2, default=str))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
