"""Run the deterministic 45-node Titahi Bay localisation experiment."""

import json

from p4p.titahi_bay import run_titahi_bay

print(json.dumps(run_titahi_bay(), indent=2, sort_keys=True))
