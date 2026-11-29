import copy
import io
import json
import shutil
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from model_lab.artifacts import IntegrityError, load_model
from model_lab.data import (
    AMOUNTS,
    EXCLUDED,
    FEATURES,
    TARGET,
    assign_splits,
    digest_file,
    fingerprint,
    read_source,
    validate_records,
)
from model_lab.metrics import bootstrap, metrics, reliability
from model_lab.registry import ConflictError, Registry
from model_lab.review import drift_profile
from model_lab.service import Scorer, strict_json
from model_lab.source import ROOT
from model_lab.source import atomic_bytes, fetch
from model_lab.training import probability


class SourceAndSplitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = read_source()
        cls.splits = pd.read_csv(ROOT / "data/derived/splits.csv")

    def test_public_source_and_exact_conservation(self):
        self.assertEqual(len(self.frame), 30000)
        self.assertEqual(self.frame[TARGET].sum(), 6636)
        self.assertEqual(self.frame.ID.tolist(), self.splits.source_id.tolist())
        self.assertEqual(
            digest_file(ROOT / "data/raw/credit-default.xls"),
            "30c6be3abd8dcfd3e6096c828bad8c2f011238620f5369220bd60cfc82700933",
        )
        self.assertEqual(
            digest_file(ROOT / "data/raw/uci-credit-default.zip"),
            "56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602",
        )

    def test_duplicate_behavior_never_crosses_partitions(self):
        np.testing.assert_array_equal(
            fingerprint(self.frame), self.splits.behavioral_group
        )
        self.assertEqual(
            self.splits.groupby("behavioral_group")["split"].nunique().max(), 1
        )
        self.assertEqual(self.splits.behavioral_group.nunique(), 29183)

    def test_split_is_reproducible(self):
        config = json.loads((ROOT / "config/experiment.json").read_text())
        expected = assign_splits(self.frame, config)
        pd.testing.assert_frame_equal(expected, self.splits, check_dtype=False)

    def test_identifiers_demographics_and_target_do_not_change_group(self):
        changed = self.frame.iloc[:30].copy()
        changed[EXCLUDED] = 999
        changed[TARGET] = 1 - changed[TARGET]
        np.testing.assert_array_equal(
            fingerprint(changed), fingerprint(self.frame.iloc[:30])
        )

    def test_preprocessing_fitted_only_on_training(self):
        for version in ["logistic-v1", "boosted-v1"]:
            bundle, _, _ = load_model(version)
            train = self.frame.loc[self.splits.split.eq("train"), AMOUNTS]
            np.testing.assert_allclose(
                bundle["transformer"].named_transformers_["amounts"].mean_,
                train.mean(),
                rtol=0,
                atol=1e-8,
            )
            self.assertEqual(list(bundle["transformer"].feature_names_in_), FEATURES)

    def test_changed_download_cannot_replace_accepted_source(self):
        (ROOT / "runtime").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "runtime") as temporary:
            directory = Path(temporary)
            (directory / "data/raw").mkdir(parents=True)
            original = directory / "data/raw/credit-default.xls"
            original.write_bytes(b"accepted")
            with patch("model_lab.source.ROOT", directory), patch(
                "model_lab.source.urlopen",
                return_value=io.BytesIO(b"unexpected publisher bytes"),
            ):
                with self.assertRaises(ValueError):
                    fetch()
            self.assertEqual(original.read_bytes(), b"accepted")
            with patch(
                "model_lab.source.os.replace",
                side_effect=OSError("interrupted publication"),
            ):
                with self.assertRaises(OSError):
                    atomic_bytes(original, b"new source")
            self.assertEqual(original.read_bytes(), b"accepted")


class ContractAndMetricsTests(unittest.TestCase):
    def test_drift_constant_reference_and_invalid_inputs(self):
        self.assertEqual(drift_profile([10] * 20, [10] * 10)["psi"], 0)
        self.assertGreater(drift_profile([10] * 20, [20] * 10)["psi"], 0)
        for invalid in [[], [float("nan")], [[1, 2]]]:
            with self.assertRaises(ValueError):
                drift_profile([1, 2], invalid)

    def setUp(self):
        self.payload = json.loads((ROOT / "data/example-request.json").read_text())

    def test_training_serving_parity_and_feature_order(self):
        reference = json.loads(
            (ROOT / "reports/training-parity-reference.json").read_text()
        )["probabilities"]
        reversed_fields = [
            {key: record[key] for key in reversed(FEATURES)}
            for record in self.payload["records"]
        ]
        frame = validate_records(reversed_fields)
        for name in reference:
            bundle, _, _ = load_model(name + "-v1")
            np.testing.assert_allclose(
                probability(bundle, frame), reference[name], rtol=0, atol=1e-12
            )

    def test_numeric_envelope_rejects_nonfinite_bool_fraction_huge(self):
        for invalid in [
            None,
            True,
            "10000",
            float("nan"),
            float("inf"),
            -float("inf"),
            1.5,
            10**1000,
            0,
            -10,
        ]:
            with self.subTest(value=str(invalid)[:30]):
                records = copy.deepcopy(self.payload["records"])
                records[0]["LIMIT_BAL"] = invalid
                with self.assertRaises(ValueError):
                    validate_records(records)

    def test_missing_unknown_and_protected_attributes_rejected(self):
        for field in EXCLUDED + [TARGET, "UNKNOWN"]:
            records = copy.deepcopy(self.payload["records"])
            records[0][field] = 1
            with self.assertRaises(ValueError):
                validate_records(records)
        records[0].pop(field)
        records[0].pop("PAY_0")
        with self.assertRaises(ValueError):
            validate_records(records)

    def test_negative_bill_is_valid_but_negative_payment_is_not(self):
        records = copy.deepcopy(self.payload["records"])
        records[0]["BILL_AMT1"] = -1000
        validate_records(records)
        records[0]["PAY_AMT1"] = -1
        with self.assertRaises(ValueError):
            validate_records(records)

    def test_batch_dimensions_and_source_codes(self):
        for records in [[], {}, [self.payload["records"][0]] * 129, [None]]:
            with self.assertRaises(ValueError):
                validate_records(records)
        self.payload["records"][0]["PAY_0"] = 9
        validate_records(self.payload["records"])
        self.payload["records"][0]["PAY_0"] = 10
        with self.assertRaises(ValueError):
            validate_records(self.payload["records"])

    def test_json_duplicate_and_nonstandard_values(self):
        for raw in ['{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}']:
            with self.assertRaises(ValueError):
                strict_json(raw)

    def test_metrics_against_hand_calculation(self):
        value = metrics([0, 1], [0.25, 0.75])
        self.assertAlmostEqual(value["brier"], 0.0625)
        self.assertAlmostEqual(value["log_loss"], -np.log(0.75))
        self.assertEqual(value["roc_auc"], 1)
        self.assertEqual(value["average_precision"], 1)
        for values in [[np.nan, 0.5], [[0.1], [0.5]], [0.1], [-0.1, 1.1]]:
            with self.assertRaises(ValueError):
                metrics([0, 1], values)

    def test_reliability_edges_empty_bins_and_conservation(self):
        bins = reliability([0, 1, 1], [0, 0.1, 1])
        self.assertEqual(sum(row["count"] for row in bins), 3)
        self.assertEqual(bins[0]["count"], 1)
        self.assertEqual(bins[1]["count"], 1)
        self.assertEqual(bins[-1]["count"], 1)
        self.assertIsNone(bins[3]["observed_rate"])
        for row in bins:
            if row["count"]:
                self.assertLessEqual(row["wilson_lower"], row["observed_rate"] + 1e-15)
                self.assertGreaterEqual(
                    row["wilson_upper"], row["observed_rate"] - 1e-15
                )

    def test_group_bootstrap_is_deterministic(self):
        y = np.tile([0, 1, 0, 1], 20)
        p = np.tile([0.1, 0.6, 0.3, 0.8], 20)
        groups = np.repeat(np.arange(40), 2)
        self.assertEqual(
            bootstrap(y, p, groups, 25, 42), bootstrap(y, p, groups, 25, 42)
        )

    def test_drift_conserves_outside_values_and_unchanged_is_zero(self):
        reference = np.arange(1, 101)
        unchanged = drift_profile(reference, reference)
        shifted = drift_profile(reference, reference * 2)
        self.assertEqual(unchanged["psi"], 0)
        self.assertGreater(shifted["psi"], 0)
        self.assertEqual(sum(row["observed_count"] for row in shifted["bins"]), 100)


class RegistryTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "runtime").mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / "runtime")
        self.root = Path(self.temp.name)
        for directory in ["artifacts", "data", "config", "reports"]:
            shutil.copytree(ROOT / directory, self.root / directory)
        self.registry = Registry(self.root / "registry.sqlite", self.root)
        for version in ["logistic-v1", "boosted-v1"]:
            self.registry.register(version)

    def tearDown(self):
        self.temp.cleanup()

    def test_artifact_hash_checked_before_deserialization(self):
        path = self.root / "artifacts/boosted-v1/model.skops"
        path.write_bytes(b"corrupted")
        with patch("model_lab.artifacts.skio.get_untrusted_types") as inspect:
            with self.assertRaises(IntegrityError):
                load_model("boosted-v1", self.root)
            inspect.assert_not_called()

    def test_unknown_types_and_path_traversal_rejected(self):
        with self.assertRaises(IntegrityError):
            load_model("../boosted-v1", self.root)
        with patch(
            "model_lab.artifacts.skio.get_untrusted_types",
            return_value=["malicious.Custom"],
        ):
            with self.assertRaises(IntegrityError):
                load_model("boosted-v1", self.root)

    def test_manifest_mutation_rejects_existing_registration(self):
        path = self.root / "artifacts/boosted-v1/manifest.json"
        path.write_text(path.read_text() + " ")
        with self.assertRaises(IntegrityError):
            self.registry.register("boosted-v1")

    def test_manifest_cannot_change_frozen_selection_gates(self):
        path = self.root / "artifacts/boosted-v1/manifest.json"
        manifest = json.loads(path.read_text())
        manifest["promotion_gates"] = {"invented_gate": True}
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(IntegrityError):
            load_model("boosted-v1", self.root)

    def test_schema_and_lineage_tampering_fail_before_decode(self):
        schema = self.root / "data/feature-schema.json"
        schema.write_text(schema.read_text() + " ", encoding="utf-8")
        with patch("model_lab.artifacts.skio.loads") as decode:
            with self.assertRaises(IntegrityError):
                load_model("boosted-v1", self.root)
            decode.assert_not_called()

    def test_atomic_failure_preserves_pointer_and_audit(self):
        self.registry.change("logistic-v1", 0, "Initial release")
        before = self.registry.snapshot(), self.registry.history()
        with self.assertRaises(RuntimeError):
            self.registry.change(
                "boosted-v1", 1, "Injected failure", fail_before_commit=True
            )
        self.assertEqual(before, (self.registry.snapshot(), self.registry.history()))

    def test_rollback_requires_previous_release(self):
        self.registry.change("logistic-v1", 0, "Initial release")
        with self.assertRaises(ConflictError):
            self.registry.change("boosted-v1", 1, "Never released", action="rollback")
        self.registry.change("boosted-v1", 1, "Selected release")
        self.registry.change("logistic-v1", 2, "Rollback drill", action="rollback")
        self.assertEqual(self.registry.snapshot()["version"], "logistic-v1")
        self.assertEqual(self.registry.snapshot()["generation"], 3)

    def test_stale_concurrent_writers_exactly_one_commits(self):
        barrier = threading.Barrier(2)

        def release(version):
            barrier.wait()
            try:
                self.registry.change(version, 0, "Concurrent release")
                return "committed"
            except ConflictError:
                return "stale"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(release, ["logistic-v1", "boosted-v1"]))
        self.assertEqual(sorted(results), ["committed", "stale"])
        self.assertEqual(len(self.registry.history()), 1)

    def test_warm_service_cache_does_not_hide_corruption(self):
        self.registry.change("boosted-v1", 0, "Selected release")
        scorer = Scorer(self.registry)
        payload = json.loads((ROOT / "data/example-request.json").read_text())
        scorer.score(payload)
        (self.root / "artifacts/boosted-v1/model.skops").write_bytes(b"corrupted")
        with self.assertRaises(IntegrityError):
            scorer.score(payload)


if __name__ == "__main__":
    unittest.main()
