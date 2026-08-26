"""Frozen raw-GIS source-snapshot identity and byte verification.

The Option B parent network is built from ONE frozen, immutable raw-GIS
snapshot. This module is the single place that names that snapshot, records its
expected byte checksums, and loads it **read-only**.

Nothing here writes into the snapshot directory. The generator's own
``load_local_gis_snapshot`` copies the layers into its output package's
``raw_gis/``; the parent build must not do that, because the parent package
records the snapshot *by identity and checksum* instead of duplicating ~9 MB of
GeoJSON.

The expected checksums below are transcribed from the snapshot's own
``PROVENANCE.md``, which documents the byte-identical restore from the historical
Git blobs. They are re-verified on every parent build.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[1]

#: Stable identity of the frozen raw-GIS capture the parent descends from.
#: Recorded in every generated parent artefact so the source can be re-verified.
SOURCE_SNAPSHOT_ID = "map_backed_titahi_bay_20260613"

DEFAULT_SNAPSHOT_DIR = (
    ROOT / "data" / "previous_generated" / SOURCE_SNAPSHOT_ID / "raw_gis"
)

#: GIS layers consumed, in the generator's own order (kept identical so the
#: parent build reproduces the canonical generator's raw statistics exactly).
SNAPSHOT_LAYERS = (
    "water_pipes",
    "water_hydrants",
    "water_valves",
    "water_reservoirs_tanks",
    "water_fittings_nodes",
)

#: sha256 of each frozen snapshot file, from the snapshot's PROVENANCE.md.
EXPECTED_SHA256: dict[str, str] = {
    "water_fittings_nodes.geojson": "8fcf500853257f9221840fb0e784425cd37f6aa4f16e138078de702765a3e35e",
    "water_hydrants.geojson": "c3f959b9c8b6cde48d5a42382934f445ff5179f543094051192eb5c00b5a39a0",
    "water_pipes.geojson": "a73a8df25d5a3b43f1d6a86b1cfeffa72f20c1cf540f39e7de1b8ea9787b0e2d",
    "water_reservoirs_tanks.geojson": "56e089f65c72394fdad5da1a5514b4167a4ee72c09b01dcf2fed938065d25e25",
    "water_valves.geojson": "9556e4014197e6042f3999b91c087f7f9ab1404702b3f8825fbd092aaea76160",
}

#: Byte sizes recorded alongside the checksums in PROVENANCE.md.
EXPECTED_BYTES: dict[str, int] = {
    "water_fittings_nodes.geojson": 955067,
    "water_hydrants.geojson": 289513,
    "water_pipes.geojson": 4911518,
    "water_reservoirs_tanks.geojson": 3152,
    "water_valves.geojson": 3177311,
}

ARCGIS_SERVICE_URL = (
    "https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/"
    "PCC_3_Waters_Underground_Services/MapServer"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class SnapshotVerificationError(RuntimeError):
    """Raised when the frozen snapshot no longer matches its recorded bytes."""


def verify_snapshot(snapshot_dir: Path | None = None, *, strict: bool = True) -> dict:
    """Check every frozen snapshot file against its recorded sha256 and size.

    Returns a machine-readable verification block suitable for embedding in the
    generated parent package. With ``strict`` (the default) any mismatch raises,
    because a parent built from drifted source bytes is not the canonical parent.
    """
    snapshot_dir = Path(snapshot_dir or DEFAULT_SNAPSHOT_DIR)
    files: dict[str, dict] = {}
    problems: list[str] = []
    for filename, expected_hash in sorted(EXPECTED_SHA256.items()):
        path = snapshot_dir / filename
        if not path.exists():
            problems.append(f"missing snapshot file: {path}")
            files[filename] = {"present": False}
            continue
        actual_hash = sha256_file(path)
        actual_bytes = path.stat().st_size
        expected_bytes = EXPECTED_BYTES[filename]
        matches = actual_hash == expected_hash and actual_bytes == expected_bytes
        if not matches:
            problems.append(
                f"{filename}: sha256 {actual_hash} ({actual_bytes} bytes) "
                f"!= expected {expected_hash} ({expected_bytes} bytes)"
            )
        files[filename] = {
            "present": True,
            "sha256": actual_hash,
            "sha256_expected": expected_hash,
            "bytes": actual_bytes,
            "bytes_expected": expected_bytes,
            "matches_expected": bool(matches),
        }

    block = {
        "source_snapshot_id": SOURCE_SNAPSHOT_ID,
        "snapshot_dir": str(snapshot_dir),
        "arcgis_service_url": ARCGIS_SERVICE_URL,
        "files": files,
        "all_files_match_expected": not problems,
        "problems": problems,
    }
    if problems and strict:
        raise SnapshotVerificationError(
            "Frozen raw-GIS snapshot verification failed:\n  - " + "\n  - ".join(problems)
        )
    return block


def load_snapshot_layers(snapshot_dir: Path | None = None) -> dict[str, dict]:
    """Read the frozen GeoJSON layers without writing anything back.

    Mirrors ``generate_realistic_map_network.load_local_gis_snapshot`` in what it
    returns (a ``{layer_name: FeatureCollection}`` mapping, missing optional
    layers becoming empty collections) but treats the snapshot as immutable.
    """
    snapshot_dir = Path(snapshot_dir or DEFAULT_SNAPSHOT_DIR)
    if not snapshot_dir.exists():
        raise FileNotFoundError(f"GIS snapshot directory does not exist: {snapshot_dir}")

    layers: dict[str, dict] = {}
    for layer_name in SNAPSHOT_LAYERS:
        path = snapshot_dir / f"{layer_name}.geojson"
        if not path.exists():
            if layer_name == "water_pipes":
                raise FileNotFoundError(f"Required water-main snapshot missing: {path}")
            layers[layer_name] = {"type": "FeatureCollection", "features": []}
            continue
        with open(path, "r", encoding="utf-8") as handle:
            layers[layer_name] = json.load(handle)
    return layers
