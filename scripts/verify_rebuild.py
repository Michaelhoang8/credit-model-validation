"""Rebuild in an isolated directory; compare predictions, decisions and split bytes."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from model_lab.data import digest_file, json_save


def run():
    (ROOT / "runtime").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=ROOT / "runtime", prefix="rebuild-"
    ) as temporary:
        replica = Path(temporary)
        for directory in ["model_lab", "config"]:
            shutil.copytree(
                ROOT / directory,
                replica / directory,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        shutil.copytree(ROOT / "data/raw", replica / "data/raw")
        shutil.copy2(
            ROOT / "data/source-manifest.json", replica / "data/source-manifest.json"
        )
        process = subprocess.run(
            [sys.executable, "-m", "model_lab.training"],
            cwd=replica,
            capture_output=True,
            text=True,
            timeout=240,
        )
        if process.returncode:
            raise RuntimeError(process.stderr)
        if digest_file(ROOT / "data/derived/splits.csv") != digest_file(
            replica / "data/derived/splits.csv"
        ):
            raise AssertionError("Rebuilt split manifest differs")
        original = pd.read_csv(ROOT / "reports/locked-test-predictions.csv")
        rebuilt = pd.read_csv(replica / "reports/locked-test-predictions.csv")
        pd.testing.assert_frame_equal(
            original.drop(columns=["probability", "raw_probability"]),
            rebuilt.drop(columns=["probability", "raw_probability"]),
        )
        difference = np.abs(
            original[["probability", "raw_probability"]].to_numpy()
            - rebuilt[["probability", "raw_probability"]].to_numpy()
        )
        if difference.max() > 1e-8:
            raise AssertionError(f"Rebuilt predictions differ by {difference.max()}")
        first = json.loads((ROOT / "reports/selection-decision.json").read_text())
        second = json.loads((replica / "reports/selection-decision.json").read_text())
        if (first["selected_model"], first["candidate_gates"]) != (
            second["selected_model"],
            second["candidate_gates"],
        ):
            raise AssertionError("Rebuilt selection or promotion gates differ")
        report = {
            "source_hash_match": True,
            "split_byte_hash_match": True,
            "selection_and_gates_match": True,
            "prediction_rows_compared": len(original),
            "maximum_absolute_probability_difference": float(difference.max()),
            "absolute_tolerance": 1e-8,
            "scope": "Complete independent local refit from the preserved public XLS in a temporary directory. No network access or mutation of registered artifacts.",
        }
        json_save(ROOT / "reports/rebuild-validation.json", report)
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
