"""Hash-checked paths for every retained input; no scientific code imports."""

import hashlib
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCK = json.loads((HERE / "input_lock.json").read_text(encoding="utf-8"))


class FigureStopped(RuntimeError):
    """A declared data or numerical stop condition prevents this figure."""


def path(key):
    item = LOCK[key]
    p = ROOT / item["path"]
    if not p.is_file():
        raise FigureStopped(f"Missing input: {p}")
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    if actual != item["sha256"] or item["register_status"] == "MISMATCH":
        raise FigureStopped(f"Input hash mismatch: {p}; expected {item['sha256']}; actual {actual}")
    return p


def frame(key):
    data = pd.read_csv(path(key))
    data["_source_row"] = data.index + 2
    return data


def read_json(key):
    return json.loads(path(key).read_text(encoding="utf-8"))


def verify_all():
    return {key: str(path(key)) for key in LOCK}
