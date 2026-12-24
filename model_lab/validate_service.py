"""Exercise real local HTTP, release transactions, rejection and rollback paths."""

import copy
import json
import platform
import shutil
import tempfile
import threading
import time
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

from .data import json_save
from .registry import Registry
from .service import make_server
from .source import ROOT


def request(url, payload=None, raw=None):
    data = (
        raw
        if raw is not None
        else (json.dumps(payload).encode() if payload is not None else None)
    )
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def run():
    (ROOT / "runtime").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "runtime", prefix="service-check-"
    ) as temporary:
        from pathlib import Path

        root = Path(temporary)
        for directory in ["artifacts", "data", "config", "reports"]:
            shutil.copytree(ROOT / directory, root / directory)
        registry = Registry(root / "registry.sqlite", root)
        for version in ["logistic-v1", "boosted-v1"]:
            registry.register(version)
        registry.change("logistic-v1", 0, "Controlled local baseline release")
        server = make_server(registry)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{server.server_port}"
        payload = json.loads((ROOT / "data/example-request.json").read_text())
        reference = json.loads(
            (ROOT / "reports/training-parity-reference.json").read_text()
        )["probabilities"]
        checks = []

        def check(name, condition):
            if not condition:
                raise AssertionError(name)
            checks.append({"name": name, "passed": True})

        try:
            code, first = request(base + "/v1/scores", payload)
            check(
                "Baseline HTTP parity",
                code == 200
                and np.allclose(
                    first["probabilities"], reference["logistic"], rtol=0, atol=1e-12
                ),
            )
            registry.change("boosted-v1", 1, "Promote selection-split winner")
            code, second = request(base + "/v1/scores", payload)
            check(
                "Selected model HTTP parity",
                code == 200
                and np.allclose(
                    second["probabilities"], reference["boosted"], rtol=0, atol=1e-12
                ),
            )
            stale = {**payload, "expected_generation": 1}
            check(
                "Stale generation returns 409",
                request(base + "/v1/scores", stale)[0] == 409,
            )
            before = registry.snapshot(), registry.history()
            try:
                registry.change(
                    "logistic-v1",
                    2,
                    "Injected rollback failure",
                    action="rollback",
                    fail_before_commit=True,
                )
                raise AssertionError("Expected controlled transaction failure")
            except RuntimeError:
                pass
            check(
                "Interrupted rollback leaves pointer and history unchanged",
                before == (registry.snapshot(), registry.history()),
            )
            artifact = root / "artifacts/boosted-v1/model.skops"
            clean = artifact.read_bytes()
            artifact.write_bytes(clean[:-1] + bytes([clean[-1] ^ 1]))
            check(
                "Warm cached model fails closed after byte corruption",
                request(base + "/v1/scores", payload)[0] == 503,
            )
            check(
                "Health reflects corrupted artifact",
                request(base + "/health")[0] == 503,
            )
            artifact.write_bytes(clean)
            registry.change(
                "logistic-v1",
                2,
                "Verified rollback to previously released baseline",
                action="rollback",
            )
            code, restored = request(base + "/v1/scores", payload)
            check(
                "Rollback restores original probabilities",
                code == 200
                and restored["probabilities"] == first["probabilities"]
                and restored["generation"] == 3,
            )
            registry.change(
                "boosted-v1", 3, "Restore selected local model after rollback drill"
            )
            check("Health is ready after recovery", request(base + "/health")[0] == 200)
            failures = {}
            for name, mutation in {
                "protected attribute": lambda value: value["records"][0].update(
                    {"SEX": 1}
                ),
                "missing feature": lambda value: value["records"][0].pop("LIMIT_BAL"),
                "boolean value": lambda value: value["records"][0].update(
                    {"LIMIT_BAL": True}
                ),
                "null value": lambda value: value["records"][0].update(
                    {"LIMIT_BAL": None}
                ),
                "unknown source code": lambda value: value["records"][0].update(
                    {"PAY_0": 99}
                ),
                "oversized batch": lambda value: value.update(
                    {"records": value["records"] * 9}
                ),
                "wrong schema": lambda value: value.update(
                    {"schema_version": "unknown"}
                ),
            }.items():
                invalid = copy.deepcopy(payload)
                mutation(invalid)
                code, body = request(base + "/v1/scores", invalid)
                failures[name] = {"status": code, "error": body["error"]}
                check(f"Reject {name}", code == 400)
            for name, raw in {
                "NaN": b'{"schema_version": NaN}',
                "infinity": b'{"schema_version": Infinity}',
                "duplicate JSON key": b'{"records": [], "records": []}',
            }.items():
                check(f"Reject {name}", request(base + "/v1/scores", raw=raw)[0] == 400)
            benchmarks = []
            for size in [1, 16]:
                measured = {**payload, "records": payload["records"][:size]}
                for _ in range(5):
                    request(base + "/v1/scores", measured)
                durations = []
                for _ in range(100):
                    started = time.perf_counter()
                    code, _ = request(base + "/v1/scores", measured)
                    durations.append((time.perf_counter() - started) * 1000)
                    if code != 200:
                        raise AssertionError("Measured request failed")
                benchmarks.append(
                    {
                        "batch_rows": size,
                        "requests": len(durations),
                        "warmup_requests_excluded": 5,
                        "p50_ms": float(np.quantile(durations, 0.5)),
                        "p95_ms": float(np.quantile(durations, 0.95)),
                        "min_ms": min(durations),
                        "max_ms": max(durations),
                        "errors": 0,
                    }
                )
            report = {
                "measured_at_utc": datetime.now(timezone.utc).isoformat(),
                "environment": {
                    "platform": platform.platform(),
                    "python": platform.python_version(),
                    "processor": platform.processor(),
                },
                "method": "Single client, sequential HTTP over loopback; 100 requests per batch size after 5 warmups. Includes JSON, source/artifact integrity hashing and HTTP transport. No external network or load-capacity claim.",
                "checks": checks,
                "checks_passed": len(checks),
                "rejected_examples": failures,
                "latency": benchmarks,
                "release_history": registry.history(),
                "fixture_scope": "Temporary local registry and byte corruption; original checked-in artifacts never modified.",
            }
            json_save(ROOT / "reports/service-validation.json", report)
            print(
                json.dumps(
                    {"checks_passed": len(checks), "latency": benchmarks}, indent=2
                )
            )
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)


if __name__ == "__main__":
    run()
