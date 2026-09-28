"""Checks for the SNR large-file verify/pin/backup helpers (synthetic files only)."""
from __future__ import annotations

import gzip
import hashlib
import json

import pytest
from representation_study.candidate_density import snr_large_files as lf


def gz_bytes(payload: bytes, mtime: int) -> bytes:
    import io
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=mtime) as handle:
        handle.write(payload)
    return buffer.getvalue()


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    files = {"a/big.jsonl": b'{"x":1}\n' * 50, "a/table.csv.gz": gz_bytes(b"k,v\n1,2\n" * 50, mtime=1)}
    entries = []
    for relative, data in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        entries.append({"path": relative, "bytes": len(data), "sha256": lf.sha256_file(path)})
    inventory = root / "inventory.json"
    inventory.write_text(json.dumps({"excluded_new_payloads": entries}))
    return root, inventory, root / "register.json"


def test_verify_reports_exact_and_missing(repo):
    root, inventory, register = repo
    assert [r["status"] for r in lf.verify(root, inventory, register)] == ["exact", "exact"]
    (root / "a/big.jsonl").unlink()
    assert [r["ok"] for r in lf.verify(root, inventory, register)] == [False, True]


def test_gzip_header_change_passes_only_after_pin(repo, monkeypatch):
    root, inventory, register = repo
    monkeypatch.setattr(lf, "ROOT", root)
    lf.pin(root, inventory, register)
    with pytest.raises(lf.LargeFileError):
        lf.pin(root, inventory, register)  # written once
    # Same content, different gzip mtime: raw hash changes, content hash does not.
    (root / "a/table.csv.gz").write_bytes(gz_bytes(b"k,v\n1,2\n" * 50, mtime=99))
    row = lf.verify(root, inventory, register)[1]
    assert row["ok"] and row["status"].startswith("content-identical")
    (root / "a/table.csv.gz").write_bytes(gz_bytes(b"k,v\n1,3\n" * 50, mtime=99))
    assert not lf.verify(root, inventory, register)[1]["ok"]


def test_backup_copies_and_refuses_to_overwrite(repo, tmp_path):
    root, inventory, register = repo
    dest = tmp_path / "backup"
    assert all(r["status"] == "exact" for r in lf.backup(dest, root, inventory, register))
    assert lf.backup(dest, root, inventory, register)  # identical copies are skipped
    (dest / "a/big.jsonl").write_bytes(b"tampered")
    with pytest.raises(lf.LargeFileError):
        lf.backup(dest, root, inventory, register)
    with pytest.raises(lf.LargeFileError):
        lf.backup(root / "inside", root, inventory, register)


def test_compare_outputs_accepts_gzip_header_change_only(tmp_path):
    analysis = tmp_path / "05_analysis"
    analysis.mkdir()
    (analysis / "t.csv").write_bytes(b"a\n1\n")
    (analysis / "r.csv.gz").write_bytes(gz_bytes(b"x\n", mtime=5))
    prefix = f"{lf.PACKAGE}/05_analysis/"
    stored = {prefix + "t.csv": lf.sha256_file(analysis / "t.csv"), prefix + "r.csv.gz": "0" * 64,
              prefix + "gone.csv": "1" * 64}
    reference = gz_bytes(b"x\n", mtime=1)
    register = {prefix + "r.csv.gz": {"content_sha256": hashlib.sha256(b"x\n").hexdigest()}}
    rows = {r["file"]: r for r in lf.compare_outputs(analysis, stored, register)}
    assert rows["t.csv"]["status"] == "exact"
    assert rows["r.csv.gz"]["ok"] and reference != (analysis / "r.csv.gz").read_bytes()
    assert rows["gone.csv"]["status"] == "not produced"
    unpinned = {r["file"]: r for r in lf.compare_outputs(analysis, stored, None)}
    assert not unpinned["r.csv.gz"]["ok"]  # no pinned hash and no verified original
