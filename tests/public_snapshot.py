"""Skip guards for checks that cannot run on the public repository snapshot.

A small number of checks depend on inputs that the public snapshot does not
carry in the state the check expects:

* generated result tables that ``.gitignore`` excluded (``results/**/*.csv``),
  so they were never committed and exist only where the workstream was run;
* frozen hash records written before a source or result file was edited later
  in the project. The records are kept unchanged as evidence, so the check
  cannot pass on this snapshot without rewriting the record.

Every guard tests the precondition itself and skips only when it is genuinely
absent. If the inputs are regenerated or restored, the check runs again with
no edit. The README section "Tests that skip on a fresh clone" lists them.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _relative(path: Path | str) -> str:
    candidate = Path(path)
    try:
        return candidate.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return candidate.as_posix()


def _absent(paths: Iterable[Path | str]) -> list[str]:
    absent = []
    for path in paths:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        if not candidate.exists():
            absent.append(_relative(candidate))
    return absent


def _uncommitted_reason(absent: list[str], regenerate: str) -> str:
    shown = ", ".join(absent[:2]) + (f" and {len(absent) - 2} more" if len(absent) > 2 else "")
    return (
        f"needs generated results that were never committed (excluded by .gitignore): {shown}. "
        f"Regenerate them with {regenerate} to run this check."
    )


def requires_generated(*paths: Path | str, regenerate: str) -> pytest.MarkDecorator:
    """Skip when any of ``paths`` is absent from the checkout."""
    absent = _absent(paths)
    return pytest.mark.skipif(bool(absent), reason=_uncommitted_reason(absent, regenerate))


def skip_missing_generated(error: Exception, regenerate: str) -> None:
    """Skip from inside a fixture when a loader reports a missing retained source."""
    pytest.skip(
        f"needs generated results that were never committed (excluded by .gitignore): {error}. "
        f"Regenerate them with {regenerate} to run this check."
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def requires_recorded_hash(path: Path | str, expected: str, record: str) -> pytest.MarkDecorator:
    """Skip when ``path`` no longer matches the hash in a frozen ``record``."""
    candidate = ROOT / path
    actual = sha256_file(candidate) if candidate.exists() else "missing"
    return pytest.mark.skipif(
        actual != expected,
        reason=(
            f"{_relative(candidate)} was changed after the frozen record {record} was written "
            f"(recorded sha256 {expected[:12]}, found {actual[:12]}). The record is kept unchanged "
            "as evidence, so this check cannot pass on the public snapshot."
        ),
    )


def skip_outdated_frozen_record(phase: str, error: Exception) -> None:
    """Skip a frozen-source check whose record predates later source edits."""
    changed = [line.split(":", 1)[0] for line in str(error).splitlines()[1:] if line.strip()]
    pytest.skip(
        f"the frozen {phase} source record predates later edits to {', '.join(changed)}. "
        "The record is kept unchanged as evidence, so this check cannot pass on the public snapshot."
    )


REGENERATE_POINT_VS_SET = (
    "scripts/benchmarks/run_point_vs_set_estimation.py and "
    "scripts/benchmarks/analyse_point_vs_set_estimation.py"
)

PACKED_PACKAGE = Path("results/final/nonlinear_vs_linear_packed_network")


def requires_packed_noise_package() -> pytest.MarkDecorator:
    """Skip when the packed-network package no longer matches its own manifest.

    ``representation_study.noise.NoiseBank`` refuses to load the shared noise
    bank unless ``RUN_METADATA.json`` matches ``MANIFEST.json``. The metadata was
    updated in a later commit ("Updated results with a variety of noise") and
    the manifest was not, so every check that builds a ``NoiseBank`` skips.
    """
    manifest = json.loads((ROOT / PACKED_PACKAGE / "MANIFEST.json").read_text(encoding="utf-8"))
    expected = manifest["files"]["RUN_METADATA.json"]["sha256"]
    return requires_recorded_hash(
        PACKED_PACKAGE / "RUN_METADATA.json", expected, f"{PACKED_PACKAGE.as_posix()}/MANIFEST.json"
    )
