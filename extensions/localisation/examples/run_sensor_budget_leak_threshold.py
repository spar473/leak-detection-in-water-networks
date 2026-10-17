"""Search leak magnitude for reliable localisation with five added sensors."""

from __future__ import annotations

import argparse
import json

from p4p.low_flow_passive import run_leak_threshold_for_sensor_budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--additional-sensors", type=int, default=5)
    parser.add_argument("--replicates-per-node", type=int, default=100)
    parser.add_argument("--seed", type=int, default=7)
    args = vars(parser.parse_args())
    try:
        result = run_leak_threshold_for_sensor_budget(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
