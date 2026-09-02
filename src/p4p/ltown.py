"""L-Town data loading and a compact WNTR hydraulic adapter."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

RATE_SUFFIXES = ("Demands", "Flows", "Leakages")


@dataclass(frozen=True)
class LtownData:
    """Aligned public BattLeDIM inputs for one calendar year."""

    inp_path: Path
    demands_lph: pd.DataFrame
    flows_m3h: pd.DataFrame
    pressures_m: pd.DataFrame
    levels_m: pd.DataFrame
    leakages_m3h: pd.DataFrame | None = None

    @property
    def index(self) -> pd.DatetimeIndex:
        return self.pressures_m.index


def read_scada_csv(path: str | Path) -> pd.DataFrame:
    """Read one BattLeDIM CSV and enforce a clean timestamp index."""
    path = Path(path)
    with path.open("r", encoding="utf-8-sig") as stream:
        header = stream.readline()
    battletdim_format = header.count(";") > header.count(",")
    frame = pd.read_csv(path, sep=";" if battletdim_format else ",", decimal="," if battletdim_format else ".")
    if frame.empty or frame.shape[1] < 2:
        raise ValueError(f"{path.name} must contain a timestamp and at least one signal")

    timestamp_column = frame.columns[0]
    timestamps = pd.to_datetime(frame.pop(timestamp_column), errors="raise")
    if timestamps.duplicated().any():
        raise ValueError(f"{path.name} contains duplicate timestamps")
    if not timestamps.is_monotonic_increasing:
        raise ValueError(f"{path.name} timestamps must be increasing")

    numeric = frame.apply(pd.to_numeric, errors="raise").astype(float)
    numeric.index = pd.DatetimeIndex(timestamps, name="Timestamp")
    return numeric


def resample_hourly(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert five-minute mean-rate/state readings to hourly means."""
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("frame must use a DatetimeIndex")
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        raise ValueError("timestamps must be unique and increasing")
    return frame.resample("1h").mean()


def _aligned(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    common = None
    for frame in frames.values():
        common = frame.index if common is None else common.intersection(frame.index)
    if common is None or common.empty:
        raise ValueError("SCADA files have no common timestamps")
    return {name: frame.loc[common] for name, frame in frames.items()}


def load_ltown(data_dir: str | Path, year: int, *, hourly: bool = True, include_truth: bool = False) -> LtownData:
    """Load L-Town without downloading or copying the external dataset."""
    data_dir = Path(data_dir)
    inp_path = data_dir / "L-TOWN.inp"
    required = {
        "demands": data_dir / f"{year}_SCADA_Demands.csv",
        "flows": data_dir / f"{year}_SCADA_Flows.csv",
        "pressures": data_dir / f"{year}_SCADA_Pressures.csv",
        "levels": data_dir / f"{year}_SCADA_Levels.csv",
    }
    missing = [str(path) for path in (inp_path, *required.values()) if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing L-Town files: " + ", ".join(missing))

    frames = {name: read_scada_csv(path) for name, path in required.items()}
    if hourly:
        frames = {name: resample_hourly(frame) for name, frame in frames.items()}
    frames = _aligned(frames)

    leakages = None
    if include_truth:
        truth_path = data_dir / f"{year}_Leakages.csv"
        if not truth_path.is_file():
            raise FileNotFoundError(f"Missing L-Town truth file: {truth_path}")
        leakages = read_scada_csv(truth_path)
        if hourly:
            leakages = resample_hourly(leakages)
        leakages = leakages.reindex(frames["pressures"].index)

    return LtownData(
        inp_path=inp_path,
        demands_lph=frames["demands"],
        flows_m3h=frames["flows"],
        pressures_m=frames["pressures"],
        levels_m=frames["levels"],
        leakages_m3h=leakages,
    )


class LtownHydraulicModel:
    """Run independent L-Town hydraulic snapshots using public, nominal inputs."""

    def __init__(self, inp_path: str | Path, *, demand_model: str = "PDD"):
        import wntr

        self._wntr = wntr
        self.inp_path = Path(inp_path)
        if not self.inp_path.is_file():
            raise FileNotFoundError(self.inp_path)
        self._base_network = wntr.network.WaterNetworkModel(str(self.inp_path))
        self.demand_model = str(demand_model).upper()
        if self.demand_model not in {"DD", "DDA", "PDD", "PDA"}:
            raise ValueError("demand_model must be DD/DDA or PDD/PDA")

    @property
    def junction_names(self) -> list[str]:
        return list(self._base_network.junction_name_list)

    @property
    def network(self):
        """Expose the read-only nominal model for topology-based evaluation."""
        return self._base_network

    @staticmethod
    def _pattern_time(timestamp: pd.Timestamp) -> int:
        timestamp = pd.Timestamp(timestamp)
        return int((timestamp.dayofweek * 24 + timestamp.hour) * 3600)

    def _snapshot_network(
        self,
        timestamp: pd.Timestamp,
        demands_lph: pd.Series | None,
        levels_m: pd.Series | None,
    ):
        wn = copy.deepcopy(self._base_network)
        pattern_time = self._pattern_time(timestamp)

        measured_demands = {} if demands_lph is None else demands_lph.dropna().to_dict()
        for name, junction in wn.junctions():
            nominal = float(sum(series.at(pattern_time) for series in junction.demand_timeseries_list))
            value = float(measured_demands.get(name, nominal * 3_600_000.0)) / 3_600_000.0
            for series in junction.demand_timeseries_list:
                series.base_value = 0.0
                series.pattern_name = None
            junction.add_demand(value, None, category="snapshot")

        for _, reservoir in wn.reservoirs():
            head = float(reservoir.head_timeseries.at(pattern_time))
            reservoir.head_timeseries.base_value = head
            reservoir.head_timeseries.pattern_name = None

        if levels_m is not None:
            for name, value in levels_m.dropna().items():
                if name in wn.tank_name_list:
                    wn.get_node(name).init_level = float(value)

        wn.options.time.duration = 0
        wn.options.time.hydraulic_timestep = 3600
        wn.options.time.report_timestep = 3600
        wn.options.hydraulic.demand_model = self.demand_model
        return wn

    def simulate(
        self,
        timestamp: pd.Timestamp,
        *,
        pressure_nodes: list[str] | tuple[str, ...],
        flow_links: list[str] | tuple[str, ...] = (),
        demands_lph: pd.Series | None = None,
        levels_m: pd.Series | None = None,
        leak_node: str | None = None,
        leak_m3h: float = 0.0,
    ) -> dict[str, pd.Series]:
        """Return one pressure/flow snapshot, optionally with a junction leak."""
        if leak_m3h < 0.0:
            raise ValueError("leak_m3h must be non-negative")
        wn = self._snapshot_network(timestamp, demands_lph, levels_m)

        if leak_node is not None:
            if leak_node not in wn.junction_name_list:
                raise ValueError(f"Unknown leak junction: {leak_node}")
            wn.get_node(leak_node).add_demand(float(leak_m3h) / 3600.0, None, category="p4p_leak")

        unknown_nodes = sorted(set(pressure_nodes) - set(wn.node_name_list))
        unknown_links = sorted(set(flow_links) - set(wn.link_name_list))
        if unknown_nodes or unknown_links:
            raise ValueError(f"Unknown sensors: nodes={unknown_nodes}, links={unknown_links}")

        results = self._wntr.sim.WNTRSimulator(wn).run_sim(convergence_error=True)
        pressure = results.node["pressure"].iloc[0].reindex(list(pressure_nodes)).astype(float)
        flow = results.link["flowrate"].iloc[0].reindex(list(flow_links)).astype(float) * 3600.0
        if not np.all(np.isfinite(pressure)) or not np.all(np.isfinite(flow)):
            raise RuntimeError("L-Town hydraulic simulation returned non-finite values")
        return {"pressure_m": pressure, "flow_m3h": flow}
