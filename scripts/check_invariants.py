"""Run meaningful invariants and persist an actual machine-readable test result."""

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from model_lab.data import json_save

suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
result = unittest.TextTestRunner(verbosity=2).run(suite)
json_save(
    ROOT / "reports/invariant-validation.json",
    {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "tests_run": result.testsRun,
        "failures": [
            {"test": str(test), "traceback": trace} for test, trace in result.failures
        ],
        "errors": [
            {"test": str(test), "traceback": trace} for test, trace in result.errors
        ],
        "skipped": len(result.skipped),
        "successful": result.wasSuccessful(),
    },
)
raise SystemExit(0 if result.wasSuccessful() else 1)
