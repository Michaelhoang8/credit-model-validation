"""Aggregate error/audit analysis and explicitly controlled drift experiments."""

import json

import numpy as np
import pandas as pd

from .data import json_save, read_source
from .metrics import metrics
from .source import ROOT


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def drift_profile(reference, observed, bins=10):
    reference = np.asarray(reference, dtype=float)
    observed = np.asarray(observed, dtype=float)
    if (
        reference.ndim != 1
        or observed.ndim != 1
        or not len(reference)
        or not len(observed)
        or not np.isfinite(reference).all()
        or not np.isfinite(observed).all()
        or not isinstance(bins, int)
        or bins < 1
    ):
        raise ValueError(
            "Drift inputs must be nonempty finite vectors and bins positive"
        )
    # Quantile edges are fit on training data only; infinities preserve all observations.
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if len(edges) == 1:
        edges = np.array([-np.inf, edges[0], np.nextafter(edges[0], np.inf), np.inf])
    else:
        edges[0], edges[-1] = -np.inf, np.inf
    left = np.histogram(reference, edges)[0]
    right = np.histogram(observed, edges)[0]
    p = np.clip(left / len(reference), 1e-6, None)
    q = np.clip(right / len(observed), 1e-6, None)
    p, q = p / p.sum(), q / q.sum()
    return {
        "psi": float(np.sum((q - p) * np.log(q / p))),
        "reference_rows": len(reference),
        "observed_rows": len(observed),
        "bins": [
            {
                "lower": None if np.isneginf(a) else float(a),
                "upper": None if np.isposinf(b) else float(b),
                "training_count": int(x),
                "observed_count": int(y),
            }
            for a, b, x, y in zip(edges[:-1], edges[1:], left, right)
        ],
    }


def build_review():
    frame = read_source()
    splits = pd.read_csv(ROOT / "data/derived/splits.csv")
    predictions = pd.read_csv(ROOT / "reports/locked-test-predictions.csv")
    selected = load("reports/selection-decision.json")["selected_model"]
    scores = predictions.loc[predictions.model.eq(selected)].merge(
        frame[["ID", "SEX", "AGE", "PAY_0", "LIMIT_BAL"]],
        left_on="source_id",
        right_on="ID",
        validate="one_to_one",
    )
    scores["age_band"] = pd.cut(
        scores.AGE, [0, 29, 39, 49, 200], labels=["Under 30", "30–39", "40–49", "50+"]
    )
    scores["source_sex_code"] = scores.SEX.map(
        {1: "Source sex code 1", 2: "Source sex code 2"}
    )
    scores["latest_repayment_code"] = np.where(
        scores.PAY_0 >= 2, "Code 2 or higher", "Codes below 2"
    )
    audit = []
    for dimension in ["age_band", "source_sex_code", "latest_repayment_code"]:
        for group, subset in scores.groupby(dimension, observed=True):
            result = {"dimension": dimension, "group": str(group), "rows": len(subset)}
            if len(subset) >= 100 and subset.target.nunique() == 2:
                result["metrics"] = metrics(subset.target, subset.probability)
                result["mean_prediction"] = float(subset.probability.mean())
            else:
                result["suppressed"] = (
                    "At least 100 rows and both target classes required"
                )
            audit.append(result)
    json_save(
        ROOT / "reports/aggregate-audit.json",
        {
            "model": selected,
            "partition": "locked_test",
            "groups": audit,
            "limit": "Descriptive historical groups, not a fairness certification. Features can proxy excluded demographics. No individual decision thresholds are evaluated. Small groups suppressed. No model selection uses these results.",
        },
    )
    train = frame.loc[splits.split.eq("train")]
    selection = frame.loc[splits.split.eq("selection")]
    feature = "LIMIT_BAL"
    fixture = selection[feature].to_numpy() * 2
    drift = {
        "feature": feature,
        "units": "New Taiwan dollars",
        "reference_partition": "train",
        "baseline": drift_profile(train[feature], selection[feature]),
        "controlled_fixture": drift_profile(train[feature], fixture),
        "fixture_transform": "Multiply selection-partition LIMIT_BAL by 2; all other fields unchanged. This is a deliberate test perturbation, not observed population drift.",
        "method": "Population Stability Index on training-only quantile bins; duplicate edges merged, outside values retained, 1e-6 floor and renormalization. No universal PSI threshold or automatic promotion rule.",
    }
    json_save(ROOT / "reports/controlled-drift.json", drift)
    document = {
        "source": load("data/source-manifest.json"),
        "splits": load("reports/split-validation.json"),
        "decision": load("reports/selection-decision.json"),
        "evaluation": load("reports/locked-test-evaluation.json"),
        "audit": load("reports/aggregate-audit.json"),
        "drift": drift,
        "service": (
            load("reports/service-validation.json")
            if (ROOT / "reports/service-validation.json").exists()
            else None
        ),
        "features": load("data/feature-schema.json"),
    }
    json_save(ROOT / "reports/review.json", document)


if __name__ == "__main__":
    build_review()
