"""Compare two passive one-sensor rules for the fixed low-flow case."""

from __future__ import annotations

import argparse
import json

from p4p.low_flow_passive import run_low_flow_passive_comparison


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--true-node", type=int, required=True)
    parser.add_argument("--replicates", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=7)
    args = vars(parser.parse_args())
    try:
        result = run_low_flow_passive_comparison(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
