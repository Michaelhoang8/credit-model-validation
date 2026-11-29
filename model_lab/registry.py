"""SQLite release state with optimistic concurrency and transactional audit events."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .artifacts import IntegrityError, load_model
from .source import ROOT


class ConflictError(ValueError):
    pass


class Registry:
    def __init__(self, database, root=ROOT):
        self.database = Path(database)
        self.root = Path(root)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS models (
                    version TEXT PRIMARY KEY, manifest_hash TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS state (
                    singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                    generation INTEGER NOT NULL, version TEXT
                );
                INSERT OR IGNORE INTO state VALUES (1, 0, NULL);
                CREATE TABLE IF NOT EXISTS events (
                    generation INTEGER PRIMARY KEY, action TEXT NOT NULL,
                    previous_version TEXT, version TEXT NOT NULL,
                    reason TEXT NOT NULL, recorded_at_utc TEXT NOT NULL
                );
            """
            )

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def register(self, version):
        _, manifest, manifest_hash = load_model(version, self.root)
        gates = manifest["promotion_gates"]
        if not gates or not all(value is True for value in gates.values()):
            raise IntegrityError(
                "Candidate has not passed the declared selection gates"
            )
        with self.connect() as connection:
            old = connection.execute(
                "SELECT manifest_hash FROM models WHERE version=?", (version,)
            ).fetchone()
            if old and old[0] != manifest_hash:
                raise IntegrityError("Immutable registered version was replaced")
            connection.execute(
                "INSERT OR IGNORE INTO models VALUES (?, ?)", (version, manifest_hash)
            )
        return manifest_hash

    def snapshot(self):
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT state.generation, state.version, models.manifest_hash
                FROM state LEFT JOIN models ON state.version=models.version
                WHERE singleton=1
            """
            ).fetchone()
        return dict(row)

    def history(self):
        with self.connect() as connection:
            return [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM events ORDER BY generation"
                )
            ]

    def change(
        self,
        version,
        expected_generation,
        reason,
        action="promote",
        fail_before_commit=False,
    ):
        if (
            action not in {"promote", "rollback"}
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            raise ValueError("Release action and nonempty reason are required")
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT generation, version FROM state WHERE singleton=1"
            ).fetchone()
            if current[0] != expected_generation:
                raise ConflictError(
                    "Stale generation; reread registry before making a release"
                )
            candidate = connection.execute(
                "SELECT manifest_hash FROM models WHERE version=?", (version,)
            ).fetchone()
            if not candidate:
                raise IntegrityError("Version is not registered")
            load_model(version, self.root, candidate[0])
            if current[1] == version:
                raise ConflictError("Version is already active")
            if (
                action == "rollback"
                and not connection.execute(
                    "SELECT 1 FROM events WHERE version=?", (version,)
                ).fetchone()
            ):
                raise ConflictError("Rollback target was never successfully released")
            generation = current[0] + 1
            connection.execute(
                "UPDATE state SET version=?, generation=? WHERE singleton=1",
                (version, generation),
            )
            connection.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                (
                    generation,
                    action,
                    current[1],
                    version,
                    reason.strip(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            if fail_before_commit:
                raise RuntimeError("Controlled transaction failure before commit")
        return self.snapshot()


def initialize(database, root=ROOT):
    registry = Registry(database, root)
    for version in ["logistic-v1", "boosted-v1"]:
        registry.register(version)
    if registry.snapshot()["version"] is None:
        decision = json.loads(
            (Path(root) / "reports/selection-decision.json").read_text()
        )
        registry.change(
            f'{decision["selected_model"]}-v1', 0, "Initialize local selected model"
        )
    return registry
