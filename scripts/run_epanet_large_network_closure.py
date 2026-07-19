"""Run resumable stages of the EPANET large-network closure workstream."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from scripts.epanet_large_network_closure import (  # noqa: E402
    DEFAULT_OUTPUT,
    EPSILON,
    ROOT,
    atomic_write_json,
    atomic_write_text,
    build_identifiability,
    build_inverse_diagnostic,
    build_phase3_inventory,
    build_summaries,
    ensure_output_tree,
    execute_matrix_stage,
    initialise_empty_ledgers,
    utc_now,
    write_output_hashes,
    write_reader_files,
    write_static_workstream_files,
)

STAGES = (
    "inventory",
    "epanet",
    "local_zero",
    "local_flow_init",
    "compare",
    "identifiability",
    "inverse",
    "figures",
    "tables",
    "synthesize",
    "all",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate failure-aware, matched-equation EPANET/local sensitivity evidence "
            "from the frozen Phase 3 network family."
        )
    )
    parser.add_argument("--stage", choices=STAGES, required=True, help="Resumable stage to execute.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Canonical workstream root.")
    parser.add_argument(
        "--network-id",
        action="append",
        dest="network_ids",
        help="Frozen ID such as seed_20260721:n100; repeat for multiple networks.",
    )
    parser.add_argument("--max-networks", type=int, help="Deterministic inventory prefix for smoke tests.")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Permit a stage to update its deterministic artifacts in an existing workstream root.",
    )
    return parser


def _require_inventory(output: Path) -> None:
    if not (output / "inventory/phase3_network_inventory.csv").exists():
        raise FileNotFoundError("Run the inventory stage before solver or analysis stages")


def _record_completion(output: Path, command: str) -> None:
    manifest_path = output / "manifests/run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["last_command"] = command
    manifest["last_completed_at_utc"] = utc_now()
    network_inventory = output / "inventory/phase3_network_inventory.csv"
    sensor_inventory = output / "inventory/sensor_configuration_inventory.csv"
    candidate_inventory = output / "inventory/candidate_node_inventory.csv"
    if network_inventory.exists():
        networks = pd.read_csv(network_inventory, keep_default_na=False)
        sensors = pd.read_csv(sensor_inventory, keep_default_na=False)
        candidates = pd.read_csv(candidate_inventory, keep_default_na=False)
        manifest["frozen_network_ids"] = networks["network_id"].astype(str).tolist()
        manifest["random_seeds"] = sorted(networks["seed"].astype(int).unique().tolist())
        manifest["sensor_configuration_ids"] = sensors["dataset_id"].astype(str).tolist()
        manifest["candidate_identifiers"] = [
            f"{row.network_id}:row_{int(row.candidate_row)}:node_{int(row.node_id)}"
            for row in candidates.itertuples(index=False)
        ]
    baseline_status = output / "hydraulics/baseline_status.csv"
    if baseline_status.exists():
        baseline = pd.read_csv(baseline_status, keep_default_na=False)
        manifest["executed_network_ids"] = sorted(baseline["network_id"].astype(str).unique().tolist())
        manifest["executed_engines"] = sorted(baseline["engine"].astype(str).unique().tolist())
    manifest["perturbation"] = {"value": EPSILON, "units": "m3/s"}
    manifest["inventory_paths"] = {
        "networks": "inventory/phase3_network_inventory.csv",
        "sensors": "inventory/sensor_configuration_inventory.csv",
        "candidates": "inventory/candidate_node_inventory.csv",
    }
    atomic_write_json(manifest_path, manifest)
    history = output / "manifests/command_history.txt"
    prior = history.read_text(encoding="utf-8") if history.exists() else ""
    if not prior.rstrip().endswith(command):
        atomic_write_text(history, prior + f"{utc_now()}\t{command}\n")
    workstream_log = output / "logs/workstream.log"
    prior_log = workstream_log.read_text(encoding="utf-8") if workstream_log.exists() else ""
    atomic_write_text(workstream_log, prior_log + f"{utc_now()} completed command: {command}\n")
    write_output_hashes(output)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    output = args.output.resolve()
    try:
        output.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Output must remain inside the repository") from exc

    command = " ".join([sys.executable, str(Path(__file__).resolve()), *(argv or sys.argv[1:])])
    is_new = not output.exists() or not any(output.iterdir())
    ensure_output_tree(output, resume=args.resume)
    if is_new:
        write_static_workstream_files(output, command)
        write_reader_files(output)
        initialise_empty_ledgers(output)

    if args.stage == "inventory":
        build_phase3_inventory(output)
    elif args.stage in {"epanet", "local_zero", "local_flow_init"}:
        _require_inventory(output)
        engine = {
            "epanet": "epanet_matched",
            "local_zero": "local_zero_start",
            "local_flow_init": "local_flow_initialised",
        }[args.stage]
        execute_matrix_stage(output, engine, args.network_ids, args.max_networks)
    elif args.stage in {"compare", "identifiability"}:
        _require_inventory(output)
        build_identifiability(output)
    elif args.stage == "inverse":
        _require_inventory(output)
        build_inverse_diagnostic(output)
    elif args.stage == "figures":
        from scripts.build_epanet_large_network_closure_figures import build_figures

        build_figures(output)
    elif args.stage == "tables":
        from scripts.build_epanet_large_network_closure_figures import build_tables

        build_tables(output)
    elif args.stage == "synthesize":
        build_summaries(output)
        write_reader_files(output)
    elif args.stage == "all":
        if not (output / "inventory/phase3_network_inventory.csv").exists():
            build_phase3_inventory(output)
        for engine in ("epanet_matched", "local_zero_start", "local_flow_initialised"):
            execute_matrix_stage(output, engine, args.network_ids, args.max_networks)
        build_identifiability(output)
        build_inverse_diagnostic(output)
        build_summaries(output)
        from scripts.build_epanet_large_network_closure_figures import build_figures, build_tables

        build_figures(output)
        build_tables(output)
        write_reader_files(output)
    _record_completion(output, command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
