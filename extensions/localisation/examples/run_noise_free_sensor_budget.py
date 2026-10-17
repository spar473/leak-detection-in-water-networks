"""Run the all-node noise-free temporary-sensor budget control."""

from __future__ import annotations

import argparse
import json

from p4p.low_flow_passive import run_noise_free_sensor_budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-additional-sensors", type=int, default=None)
    args = vars(parser.parse_args())
    try:
        result = run_noise_free_sensor_budget(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
