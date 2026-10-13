"""Explicitly withhold the signature figure when the supplied matrix has wrong P."""

from inputs import FigureStopped, frame

STEM = "f04_signatures"


def build(out_dir):
    matrix, columns = frame("matrix"), frame("columns")
    frame("sensor_rows")
    frame("states")
    p = len(columns)
    unique = columns.parent_node_id.nunique()
    raise FigureStopped(
        f"Reference matrix has {len(matrix)} sensor rows and {p} candidate records / {unique} unique sites; "
        "P=178 is required. No figure or nearest-neighbour statistics produced."
    )
