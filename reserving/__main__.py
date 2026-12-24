import json
import sys

from . import backtest, page

COMMANDS = {"choose": backtest.choose, "test": backtest.test, "page": page.build}

if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
    raise SystemExit("Usage: python -m reserving choose|test|page")
print(json.dumps(COMMANDS[sys.argv[1]](), indent=2))
