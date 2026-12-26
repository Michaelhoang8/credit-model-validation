"""Loopback probability service and local review UI. No approval/decline endpoint."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

from .artifacts import IntegrityError, load_model, verified_bytes
from .data import FEATURES, SCHEMA_VERSION, validate_records
from .registry import ConflictError, initialize
from .source import ROOT
from .training import probability

RESERVE_FILES = {
    "/reserves/": ("index.html", "text/html; charset=utf-8"),
    "/reserves/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/reserves/style.css": ("style.css", "text/css; charset=utf-8"),
    "/reserves/data.json": ("data.json", "application/json"),
    "/reserves/fonts/instrument-sans.woff2": (
        "fonts/instrument-sans.woff2",
        "font/woff2",
    ),
    "/reserves/fonts/big-shoulders.woff2": ("fonts/big-shoulders.woff2", "font/woff2"),
}
CRYSTAL_FILES = {
    "/crystal/": ("crystal/index.html", "text/html; charset=utf-8"),
    **{
        f"/crystal/fonts/{name}.woff2": (f"crystal/fonts/{name}.woff2", "font/woff2")
        for name in ("title", "text400", "text700")
    },
}


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def reject(value):
        raise ValueError(f"Nonstandard JSON numeric constant: {value}")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


class Scorer:
    def __init__(self, registry):
        self.registry = registry
        self.cache = {}
        self.lock = threading.Lock()

    def score(self, payload):
        allowed = {"schema_version", "records", "expected_generation"}
        if (
            not isinstance(payload, dict)
            or set(payload) - allowed
            or not {"schema_version", "records"}.issubset(payload)
        ):
            raise ValueError(
                "Expected schema_version, records and optional expected_generation"
            )
        if payload["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Unsupported schema version")
        if "expected_generation" in payload and (
            type(payload["expected_generation"]) is not int
            or payload["expected_generation"] < 1
        ):
            raise ValueError("expected_generation must be a positive integer")
        frame = validate_records(payload["records"])
        snapshot = self.registry.snapshot()
        if not snapshot["version"]:
            raise IntegrityError("No active model is registered")
        if (
            payload.get("expected_generation", snapshot["generation"])
            != snapshot["generation"]
        ):
            raise ConflictError("Requested generation is no longer active")
        key = (snapshot["version"], snapshot["manifest_hash"])
        # Check the source bytes even for a warm cache; corruption never silently falls back.
        manifest, _, _ = verified_bytes(key[0], self.registry.root, key[1])
        with self.lock:
            if key not in self.cache:
                self.cache[key] = load_model(key[0], self.registry.root, key[1])[0]
            bundle = self.cache[key]
            scores = probability(bundle, frame)
        if not np.isfinite(scores).all() or np.any((scores < 0) | (scores > 1)):
            raise IntegrityError("Model produced invalid probabilities")
        outside = [
            feature
            for feature in FEATURES
            if (
                (
                    frame[feature] < manifest["training_feature_ranges"][feature]["min"]
                ).any()
                or (
                    frame[feature] > manifest["training_feature_ranges"][feature]["max"]
                ).any()
            )
        ]
        return {
            "schema_version": SCHEMA_VERSION,
            "model_version": snapshot["version"],
            "generation": snapshot["generation"],
            "probabilities": scores.tolist(),
            "outside_training_range": outside,
            "scope": "Historical Taiwan 2005 evaluation; probability scores only",
        }


def make_server(registry, port=0):
    scorer = Scorer(registry)
    root = registry.root

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, status, value, content_type="application/json"):
            data = (
                value
                if isinstance(value, bytes)
                else json.dumps(value, allow_nan=False).encode()
            )
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/health":
                try:
                    current = registry.snapshot()
                    if not current["version"]:
                        raise IntegrityError("No active model")
                    verified_bytes(current["version"], root, current["manifest_hash"])
                    self.respond(200, {"status": "ready", **current})
                except (ValueError, OSError, KeyError):
                    self.respond(
                        503, {"error": "Active artifact failed integrity validation"}
                    )
            elif path == "/v1/model":
                self.respond(
                    200, {**registry.snapshot(), "history": registry.history()}
                )
            elif path in {"/", "/app.js", "/style.css", "/review.json"}:
                relative = {
                    "/": "web/index.html",
                    "/app.js": "web/app.js",
                    "/style.css": "web/style.css",
                    "/review.json": "reports/review.json",
                }[path]
                kind = {
                    ".html": "text/html; charset=utf-8",
                    ".js": "text/javascript; charset=utf-8",
                    ".css": "text/css; charset=utf-8",
                    ".json": "application/json",
                }[Path(relative).suffix]
                try:
                    self.respond(200, (root / relative).read_bytes(), kind)
                except FileNotFoundError:
                    self.respond(
                        404, {"error": "Review artifact has not been generated"}
                    )
            elif path in {"/reserves", "/crystal"}:
                self.send_response(308)
                self.send_header("Location", path + "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path in CRYSTAL_FILES and (root / CRYSTAL_FILES[path][0]).is_file():
                name, kind = CRYSTAL_FILES[path]
                self.respond(200, (root / name).read_bytes(), kind)
            elif path in RESERVE_FILES:
                name, kind = RESERVE_FILES[path]
                self.respond(200, (root / "web/reserves" / name).read_bytes(), kind)
            else:
                self.respond(404, {"error": "Unknown endpoint"})

        def do_POST(self):
            if urlsplit(self.path).path != "/v1/scores":
                self.respond(404, {"error": "Unknown endpoint"})
                return
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError(
                        "Transfer-Encoding is unsupported; provide Content-Length"
                    )
                if (
                    self.headers.get("Content-Type", "").split(";")[0]
                    != "application/json"
                ):
                    raise ValueError("Content-Type must be application/json")
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 300000:
                    raise ValueError("JSON body must contain 1 to 300,000 bytes")
                self.connection.settimeout(5)
                payload = strict_json(self.rfile.read(size))
                self.respond(200, scorer.score(payload))
            except ConflictError as error:
                self.respond(409, {"error": str(error)})
            except IntegrityError:
                self.respond(
                    503, {"error": "Active artifact failed integrity validation"}
                )
            except (ValueError, TypeError, OverflowError) as error:
                self.respond(400, {"error": str(error)})
            except (OSError, KeyError):
                self.respond(503, {"error": "Model state unavailable"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(port=8791):
    registry = initialize(ROOT / "runtime/registry.sqlite")
    server = make_server(registry, port)
    print(
        f"Review and probability service: http://127.0.0.1:{server.server_port}",
        flush=True,
    )
    try:
        server.serve_forever()
    finally:
        server.server_close()
