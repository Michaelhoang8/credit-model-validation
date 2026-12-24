"""Verify locally built artifacts before decoding; no pickle or fallback model."""

import hashlib
import json
from pathlib import Path

import sklearn
import skops.io as skio

from .data import FEATURES, SCHEMA_VERSION, digest_file
from .source import ROOT

VERSIONS = {"logistic-v1", "boosted-v1"}
# Reviewed sklearn 1.7.2 internal types used by HistGradientBoostingClassifier.
# This list is code-owned; an artifact cannot supply additional trusted types.
REVIEWED_TYPES = {
    "sklearn._loss.link.Interval",
    "sklearn._loss.link.LogitLink",
    "sklearn._loss.loss.HalfBinomialLoss",
    "sklearn.ensemble._hist_gradient_boosting.binning._BinMapper",
    "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor",
}


class IntegrityError(ValueError):
    pass


def verified_bytes(version, root=ROOT, expected_manifest_hash=None):
    root = Path(root)
    if version not in VERSIONS:
        raise IntegrityError("Unknown local model version")
    directory = root / "artifacts" / version
    manifest_bytes = (directory / "manifest.json").read_bytes()
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    if expected_manifest_hash and manifest_hash != expected_manifest_hash:
        raise IntegrityError("Registered manifest has changed")
    manifest = json.loads(manifest_bytes)
    if manifest["version"] != version or manifest["artifact"] != "model.skops":
        raise IntegrityError("Artifact identity or path mismatch")
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise IntegrityError("Unsupported feature schema")
    if manifest["sklearn_version"] != sklearn.__version__:
        raise IntegrityError("Runtime sklearn differs from trained artifact")
    for key, relative in {
        "feature_schema_sha256": "data/feature-schema.json",
        "experiment_sha256": "config/experiment.json",
        "split_manifest_sha256": "data/derived/splits.csv",
        "selection_decision_sha256": "reports/selection-decision.json",
        "source_workbook_sha256": "data/raw/credit-default.xls",
    }.items():
        if manifest[key] != digest_file(root / relative):
            raise IntegrityError(f"Lineage hash mismatch: {relative}")
    decision = json.loads((root / "reports/selection-decision.json").read_bytes())
    model_name = version.removesuffix("-v1")
    if manifest["model_name"] != model_name:
        raise IntegrityError("Version and model identity disagree")
    if manifest["promotion_gates"] != decision["candidate_gates"][model_name]:
        raise IntegrityError("Artifact gates differ from the frozen selection decision")
    if manifest["selected"] != (decision["selected_model"] == model_name):
        raise IntegrityError("Artifact selection status differs from the decision")
    raw = (directory / "model.skops").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["artifact_sha256"]:
        raise IntegrityError("Model bytes do not match the registered artifact")
    return manifest, manifest_hash, raw


def load_model(version, root=ROOT, expected_manifest_hash=None):
    manifest, manifest_hash, raw = verified_bytes(version, root, expected_manifest_hash)
    unknown = set(skio.get_untrusted_types(data=raw))
    if not unknown.issubset(REVIEWED_TYPES):
        raise IntegrityError("Artifact requests types outside the reviewed allowlist")
    # Decode the exact bytes that were hashed, not a second file read.
    bundle = skio.loads(raw, trusted=sorted(REVIEWED_TYPES))
    if set(bundle) != {"transformer", "estimator", "calibrator"}:
        raise IntegrityError("Unexpected model bundle structure")
    if list(bundle["transformer"].feature_names_in_) != FEATURES:
        raise IntegrityError(
            "Trained feature order does not match the serving contract"
        )
    return bundle, manifest, manifest_hash
