"""Keep the SNR grid's large payloads local, verified and regenerable (decision D13).

Four SNR payloads of 50 MiB or more are kept out of Git. This script is the
committed method that makes that choice safe:

``verify``      Check the payloads at their recorded paths (or in a backup copy)
                against the committed SHA-256 inventory. Streaming, read-only.
``pin``         Write the large-file register once: raw SHA-256 plus the SHA-256
                of the decompressed content of each ``.csv.gz``. Gzip headers
                store a timestamp and filename, so a faithful regeneration of a
                ``.csv.gz`` has the same content but different raw bytes.
``backup``      Copy the verified payloads (and the register) to a second
                location, then re-hash the copies.
``regenerate``  Rebuild the three ``05_analysis`` payloads from the retained
                trial journals with the unchanged ``snr_derive.py`` in a
                scratch package, compare every output with the stored analysis
                manifest, and optionally restore payloads that are missing.

Roles. ``04_full/trial_bundles.jsonl`` is primary inference output: it can only
be recovered from a copy, or by rerunning the approved full-stage inference.
The three ``05_analysis`` payloads are derived from it and are regenerable.

Nothing here edits a retained file. ``regenerate`` writes only inside a new
scratch directory under the repository, and ``--restore`` only fills a path that
is empty.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = "results/candidate_density/snr_detectability_20260926_v2"
INVENTORY = ROOT / "results/candidate_density/commit_preparation_20260927/excluded_large_files.json"
REGISTER = ROOT / "results/candidate_density/snr_large_files_register.json"
ANALYSIS_MANIFEST = ROOT / PACKAGE / "05_analysis/manifest.json"
PRIMARY = f"{PACKAGE}/04_full/trial_bundles.jsonl"
JOURNALS = (f"{PACKAGE}/02_g_anchor/trial_bundles.jsonl", f"{PACKAGE}/03_pilot/key_replay/trial_bundles.jsonl", PRIMARY)
VERDICT = f"{PACKAGE}/04_full/verdict.json"
CHUNK = 1 << 20


class LargeFileError(RuntimeError):
    """A check failed; nothing further runs."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_content(path: Path) -> str:
    """SHA-256 of the bytes a reader sees: decompressed for ``.gz``, raw otherwise."""
    if path.suffix != ".gz":
        return sha256_file(path)
    digest = hashlib.sha256()
    with gzip.open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def load_inventory(path: Path = INVENTORY) -> list[dict]:
    entries = json.loads(path.read_text(encoding="utf-8"))["excluded_new_payloads"]
    if not entries or any({"path", "bytes", "sha256"} - set(e) for e in entries):
        raise LargeFileError(f"inventory {path} lacks path/bytes/sha256 entries")
    return entries


def load_register(path: Path = REGISTER) -> dict[str, dict] | None:
    if not path.exists():
        return None
    return {e["path"]: e for e in json.loads(path.read_text(encoding="utf-8"))["payloads"]}


def check_payload(root: Path, entry: dict, register: dict[str, dict] | None) -> dict:
    """Return one status row; ``ok`` is True for an exact or content-identical copy."""
    path = root / entry["path"]
    row = {"path": entry["path"], "expected_bytes": entry["bytes"], "status": "missing", "ok": False}
    if not path.is_file():
        return row
    row["bytes"] = path.stat().st_size
    row["sha256"] = sha256_file(path)
    if row["sha256"] == entry["sha256"] and row["bytes"] == entry["bytes"]:
        row.update(status="exact", ok=True)
        return row
    pinned = (register or {}).get(entry["path"], {}).get("content_sha256")
    if path.suffix == ".gz" and pinned:
        row["content_sha256"] = sha256_content(path)
        if row["content_sha256"] == pinned:
            row.update(status="content-identical (gzip header differs)", ok=True)
            return row
    row["status"] = "different bytes"
    return row


def verify(root: Path = ROOT, inventory: Path = INVENTORY, register: Path = REGISTER) -> list[dict]:
    pinned = load_register(register)
    return [check_payload(root, entry, pinned) for entry in load_inventory(inventory)]


def pin(root: Path = ROOT, inventory: Path = INVENTORY, register: Path = REGISTER) -> dict:
    if register.exists():
        raise LargeFileError(f"{register} exists; the register is written once")
    rows = verify(root, inventory, register)
    bad = [r for r in rows if r["status"] != "exact"]
    if bad:
        raise LargeFileError(f"cannot pin: payloads are not byte-exact: {[r['path'] for r in bad]}")
    payloads = []
    for entry in load_inventory(inventory):
        path = root / entry["path"]
        payloads.append({
            "path": entry["path"], "bytes": entry["bytes"], "sha256": entry["sha256"],
            "content_sha256": sha256_content(path),
            "content_hash_basis": "decompressed gzip stream" if path.suffix == ".gz" else "raw bytes",
            "role": "primary inference output" if entry["path"] == PRIMARY else "derived by snr_derive.py",
            "recover_by": ("backup copy, or rerun the approved full-stage inference (docs/REPRODUCTION.md)"
                           if entry["path"] == PRIMARY else
                           "snr_large_files.py regenerate --restore (needs the primary journal)"),
        })
    record = {
        "purpose": "Local-storage register for SNR payloads kept out of Git (decision D13).",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "inventory": inventory.relative_to(ROOT).as_posix() if inventory.is_relative_to(ROOT) else str(inventory),
        "inventory_sha256": sha256_file(inventory),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "payloads": payloads,
    }
    register.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def backup(dest: Path, root: Path = ROOT, inventory: Path = INVENTORY, register: Path = REGISTER) -> list[dict]:
    dest = dest.resolve()
    if dest == root.resolve() or dest.is_relative_to(root.resolve()):
        raise LargeFileError("backup destination must be outside the repository")
    rows = verify(root, inventory, register)
    bad = [r for r in rows if r["status"] != "exact"]
    if bad:
        raise LargeFileError(f"refusing to back up unverified payloads: {[r['path'] for r in bad]}")
    extras = [p for p in (inventory, register) if p.exists()]
    for source in [root / r["path"] for r in rows] + extras:
        relative = source.relative_to(root)
        target = dest / relative
        if target.exists():
            if sha256_file(target) != sha256_file(source):
                raise LargeFileError(f"{target} exists with different bytes; not overwritten")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        shutil.copyfile(source, partial)
        os.replace(partial, target)
    copied = verify(dest, inventory, register)
    if not all(r["status"] == "exact" for r in copied):
        raise LargeFileError("backup copy failed re-verification")
    return copied


def link_or_copy(source: Path, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
        return "hard link"
    except OSError:
        shutil.copyfile(source, target)
        return "copy"


def compare_outputs(scratch_analysis: Path, stored: dict[str, str], register: dict[str, dict] | None) -> list[dict]:
    """Compare every regenerated file with the stored analysis manifest."""
    rows = []
    prefix = f"{PACKAGE}/05_analysis/"
    for path_key, expected in sorted(stored.items()):
        name = path_key.removeprefix(prefix)
        produced = scratch_analysis / name
        row = {"file": name, "expected_sha256": expected, "status": "not produced", "ok": False}
        if produced.is_file():
            row["sha256"] = sha256_file(produced)
            if row["sha256"] == expected:
                row.update(status="exact", ok=True)
            elif produced.suffix == ".gz":
                pinned = (register or {}).get(path_key, {}).get("content_sha256")
                original = ROOT / path_key
                reference = pinned or (sha256_content(original) if original.is_file()
                                       and sha256_file(original) == expected else None)
                row["content_sha256"] = sha256_content(produced)
                if reference is None:
                    row["status"] = "content not comparable (no pinned content hash and no verified original)"
                elif row["content_sha256"] == reference:
                    row.update(status="content-identical (gzip header differs)", ok=True)
                else:
                    row["status"] = "different content"
            else:
                row["status"] = "different bytes"
        rows.append(row)
    return rows


def regenerate(scratch: Path | None = None, restore: bool = False, keep: bool = False) -> list[dict]:
    manifest = json.loads(ANALYSIS_MANIFEST.read_text(encoding="utf-8"))
    for journal in JOURNALS:
        path = ROOT / journal
        if not path.is_file() or sha256_file(path) != manifest["input_sha256"][journal]:
            raise LargeFileError(f"input journal missing or changed: {journal}")
    declaration = next(iter(manifest["predeclaration_sha256"].values()))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    scratch = (scratch or ROOT / ".tmp" / f"snr_regenerate_{stamp}").resolve()
    if not scratch.is_relative_to(ROOT):
        raise LargeFileError("scratch must be inside the repository (snr_derive records repo-relative paths)")
    if scratch.exists():
        raise LargeFileError(f"{scratch} exists; use a new scratch directory")
    print(f"scratch package: {scratch}")
    for relative in (*JOURNALS, VERDICT):
        link_or_copy(ROOT / relative, scratch / Path(relative).relative_to(PACKAGE))
    if manifest["environment"] != {"python": platform.python_version(), **_numeric_versions()}:
        print(f"note: derivation environment was {manifest['environment']}; this run uses "
              f"python {platform.python_version()} {_numeric_versions()}", file=sys.stderr)
    from representation_study.candidate_density import snr_derive  # heavy imports only here

    snr_derive.run(scratch, declaration)
    stored = {k: v for k, v in manifest["output_sha256"].items() if not k.endswith("/manifest.json")}
    rows = compare_outputs(scratch / "05_analysis", stored, load_register())
    if not all(r["ok"] for r in rows):
        return rows
    if restore:
        for entry in load_inventory():
            target = ROOT / entry["path"]
            if entry["path"] == PRIMARY or target.exists():
                continue
            os.replace(scratch / Path(entry["path"]).relative_to(PACKAGE), target)
            print(f"restored {entry['path']}")
    if not keep:
        shutil.rmtree(scratch)
    return rows


def _numeric_versions() -> dict:
    import numpy
    import scipy
    return {"numpy": numpy.__version__, "scipy": scipy.__version__}


def report(rows: list[dict], key: str) -> bool:
    for row in rows:
        print(f"{'OK  ' if row['ok'] else 'FAIL'} {row['status']:<42} {row[key]}")
    return all(r["ok"] for r in rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("verify", help="hash-check the payloads (read-only)")
    check.add_argument("--root", type=Path, default=ROOT, help="repository root or backup root")
    commands.add_parser("pin", help="write the large-file register once")
    copy = commands.add_parser("backup", help="copy verified payloads to a second location")
    copy.add_argument("--dest", type=Path, required=True)
    rebuild = commands.add_parser("regenerate", help="rebuild the derived payloads in a scratch package")
    rebuild.add_argument("--scratch", type=Path)
    rebuild.add_argument("--restore", action="store_true", help="move regenerated payloads into empty paths")
    rebuild.add_argument("--keep", action="store_true", help="keep the scratch package")
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            return 0 if report(verify(args.root.resolve()), "path") else 1
        if args.command == "pin":
            record = pin()
            print(f"wrote {REGISTER.relative_to(ROOT).as_posix()} ({len(record['payloads'])} payloads)")
            return 0
        if args.command == "backup":
            return 0 if report(backup(args.dest), "path") else 1
        return 0 if report(regenerate(args.scratch, args.restore, args.keep), "file") else 1
    except LargeFileError as error:
        print(f"stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
