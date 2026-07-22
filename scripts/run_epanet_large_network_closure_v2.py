"""Run resumable EPANET large-network closure v2 stages."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from scripts.epanet_large_network_closure import (  # noqa: E402
    build_identifiability,
    build_phase3_inventory,
    execute_matrix_stage,
)
from scripts.epanet_large_network_closure_v2 import (  # noqa: E402
    DEFAULT_OUTPUT,
    ROOT,
    append_command,
    build_alignment_and_margin_audit,
    finalise,
    initialise_v2,
    run_clean_and_noise_inverse,
    snapshot_v1,
)

STAGES = (
    "initialise",
    "inventory",
    "verify_v1",
    "epanet",
    "identifiability",
    "audit",
    "inverse",
    "figures",
    "tables",
    "finalise",
)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--stage", required=True, choices=STAGES)
    result.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    result.add_argument("--network-id", action="append", dest="network_ids")
    result.add_argument("--max-networks", type=int)
    result.add_argument("--resume", action="store_true")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    output = args.output.resolve()
    try:
        output.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Output must remain inside the repository") from exc
    command = " ".join([sys.executable, str(Path(__file__).resolve()), *(argv or sys.argv[1:])])
    is_new = not output.exists() or not any(output.iterdir())
    initialise_v2(output, command, resume=args.resume or not is_new)
    if args.stage == "inventory":
        build_phase3_inventory(output)
    elif args.stage == "verify_v1":
        snapshot_v1(output)
    elif args.stage == "epanet":
        execute_matrix_stage(output, "epanet_matched", args.network_ids, args.max_networks)
    elif args.stage == "identifiability":
        build_identifiability(output)
    elif args.stage == "audit":
        build_alignment_and_margin_audit(output)
    elif args.stage == "inverse":
        run_clean_and_noise_inverse(output)
    elif args.stage in {"figures", "tables"}:
        from scripts.build_epanet_large_network_closure_v2_figures import build_figures, build_tables

        (build_figures if args.stage == "figures" else build_tables)(output)
    elif args.stage == "finalise":
        append_command(output, command)
        finalise(output)
        return 0
    append_command(output, command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
