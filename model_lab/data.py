"""Source validation, explicit input contract and leakage-resistant split manifest."""

import hashlib
import json
import io
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from .source import ROOT

PAYMENT_STATUS = ["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]
AMOUNTS = (
    ["LIMIT_BAL"]
    + [f"BILL_AMT{i}" for i in range(1, 7)]
    + [f"PAY_AMT{i}" for i in range(1, 7)]
)
FEATURES = AMOUNTS + PAYMENT_STATUS
EXCLUDED = ["ID", "SEX", "EDUCATION", "MARRIAGE", "AGE"]
TARGET = "default payment next month"
SCHEMA_VERSION = "credit-behavior-v1"


def json_save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def digest_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def feature_schema():
    return {
        "version": SCHEMA_VERSION,
        "features": FEATURES,
        "excluded": EXCLUDED + [TARGET],
        "payment_status_allowed": list(range(-2, 10)),
        "amount_absolute_limit": 100000000,
        "units": "New Taiwan dollars for all amount fields; categorical source codes for repayment status.",
        "policy": "Exactly 19 feature names, finite integer values, no booleans/nulls; missing and unexpected keys rejected. Negative bill balances retained; limits and prior-payment amounts must be nonnegative, with positive credit limit.",
    }


def validate_records(records):
    if not isinstance(records, list) or not 1 <= len(records) <= 128:
        raise ValueError("records must be a list containing 1 to 128 feature objects")
    normalized = []
    for index, record in enumerate(records):
        if not isinstance(record, dict) or set(record) != set(FEATURES):
            raise ValueError(
                f"record {index} must contain exactly the 19 documented behavioral features"
            )
        row = {}
        for name in FEATURES:
            value = record[name]
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or abs(value) > 100000000
                or not np.isfinite(value)
                or value != int(value)
            ):
                raise ValueError(f"record {index}.{name} must be a finite integer")
            if name in PAYMENT_STATUS:
                if value not in range(-2, 10):
                    raise ValueError(
                        f"record {index}.{name} has unsupported source code"
                    )
            elif abs(value) > 100000000:
                raise ValueError(
                    f"record {index}.{name} exceeds the declared numeric envelope"
                )
            elif (name == "LIMIT_BAL" and value <= 0) or (
                name.startswith("PAY_AMT") and value < 0
            ):
                raise ValueError(
                    f"record {index}.{name} must be positive credit limit or nonnegative payment"
                )
            row[name] = int(value)
        normalized.append(row)
    return pd.DataFrame(normalized, columns=FEATURES)


def read_source():
    manifest = json.loads(
        (ROOT / "data/source-manifest.json").read_text(encoding="utf-8")
    )
    source = ROOT / manifest["workbook_file"]
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["workbook_sha256"]:
        raise ValueError("Published source hash mismatch")
    frame = pd.read_excel(io.BytesIO(raw), header=1, engine="xlrd")
    expected = set(FEATURES + EXCLUDED + [TARGET])
    if set(frame.columns) != expected or len(frame) != 30000:
        raise ValueError("Source shape or schema differs from accepted public snapshot")
    if (
        frame.isna().any().any()
        or not frame["ID"].is_unique
        or set(frame[TARGET].unique()) != {0, 1}
    ):
        raise ValueError(
            "Source has missing values, duplicate IDs or unexpected labels"
        )
    for start in range(0, len(frame), 128):
        validate_records(frame.iloc[start : start + 128][FEATURES].to_dict("records"))
    return frame


def fingerprint(frame):
    values = frame[FEATURES].to_numpy(dtype=np.int64)
    return np.array(
        [hashlib.sha256(",".join(map(str, row)).encode()).hexdigest() for row in values]
    )


def assign_splits(frame, config):
    groups = fingerprint(frame)
    fold = np.empty(len(frame), dtype=np.int8)
    splitter = StratifiedGroupKFold(
        n_splits=20, shuffle=True, random_state=config["seed"]
    )
    for number, (_, indices) in enumerate(
        splitter.split(frame[FEATURES], frame[TARGET], groups)
    ):
        fold[indices] = number
    assignments = np.empty(len(frame), dtype=object)
    for name, numbers in config["folds"].items():
        assignments[np.isin(fold, numbers)] = name
    result = pd.DataFrame(
        {
            "source_id": frame["ID"],
            "behavioral_group": groups,
            "fold": fold,
            "split": assignments,
        }
    )
    if result.groupby("behavioral_group")["split"].nunique().max() != 1:
        raise AssertionError("Behavioral duplicate leaked across splits")
    return result
