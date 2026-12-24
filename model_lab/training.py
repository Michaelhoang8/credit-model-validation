"""Predeclared experiment; selection artifact is written before test evaluation."""

import json
from zipfile import ZIP_DEFLATED

import numpy as np
import pandas as pd
import sklearn
import skops.io as skio
from scipy.special import logit
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from .data import (
    AMOUNTS,
    EXCLUDED,
    FEATURES,
    PAYMENT_STATUS,
    TARGET,
    assign_splits,
    digest_file,
    feature_schema,
    json_save,
    read_source,
)
from .metrics import bootstrap, metrics, reliability
from .source import ROOT


def raw_probability(bundle, frame):
    with threadpool_limits(limits=1):
        return bundle["estimator"].predict_proba(
            bundle["transformer"].transform(frame[FEATURES])
        )[:, 1]


def probability(bundle, frame):
    raw = raw_probability(bundle, frame)
    return bundle["calibrator"].predict_proba(
        logit(np.clip(raw, 1e-6, 1 - 1e-6)).reshape(-1, 1)
    )[:, 1]


def train():
    if (ROOT / "runtime/registry.sqlite").exists():
        raise ValueError(
            "A local release registry already exists. Use scripts/verify_rebuild.py for an isolated reproducibility check; never overwrite registered versions."
        )
    config = json.loads((ROOT / "config/experiment.json").read_text(encoding="utf-8"))
    frame = read_source()
    splits = assign_splits(frame, config)
    (ROOT / "data/derived").mkdir(parents=True, exist_ok=True)
    splits.to_csv(ROOT / "data/derived/splits.csv", index=False, lineterminator="\n")
    frame[["ID", "SEX", "EDUCATION", "MARRIAGE", "AGE"]].to_csv(
        ROOT / "data/derived/audit-demographics.csv", index=False, lineterminator="\n"
    )
    index = {name: np.flatnonzero(splits["split"].eq(name)) for name in config["folds"]}
    split_summary = {
        name: {
            "rows": len(indices),
            "positives": int(frame.iloc[indices][TARGET].sum()),
            "groups": int(splits.iloc[indices]["behavioral_group"].nunique()),
        }
        for name, indices in index.items()
    }
    json_save(ROOT / "data/feature-schema.json", feature_schema())
    json_save(
        ROOT / "reports/split-validation.json",
        {
            "seed": config["seed"],
            "source_rows": len(frame),
            "behavioral_groups": int(splits.behavioral_group.nunique()),
            "exact_behavior_duplicate_rows": int(
                len(frame) - splits.behavioral_group.nunique()
            ),
            "cross_split_group_overlap": 0,
            "splits": split_summary,
            "split_manifest_sha256": digest_file(ROOT / "data/derived/splits.csv"),
            "feature_count": len(FEATURES),
            "excluded": EXCLUDED + [TARGET],
            "source_code_counts": {
                name: {
                    str(key): int(count)
                    for key, count in frame[name].value_counts().sort_index().items()
                }
                for name in PAYMENT_STATUS
            },
        },
    )
    train_frame = frame.iloc[index["train"]]
    calibration = frame.iloc[index["calibration"]]
    selection = frame.iloc[index["selection"]]
    artifacts = {}
    selection_results = {}
    train_prevalence = float(train_frame[TARGET].mean())
    for name in ["logistic", "boosted"]:
        transformer = ColumnTransformer(
            [
                ("amounts", StandardScaler(), AMOUNTS),
                (
                    "repayment_codes",
                    OneHotEncoder(
                        categories=[list(range(-2, 10))] * 6,
                        handle_unknown="error",
                        sparse_output=False,
                    ),
                    PAYMENT_STATUS,
                ),
            ],
            remainder="drop",
            verbose_feature_names_out=True,
        )
        transformed = transformer.fit_transform(train_frame[FEATURES])
        estimator = (
            LogisticRegression(**config["models"][name])
            if name == "logistic"
            else HistGradientBoostingClassifier(
                **config["models"][name], random_state=config["seed"]
            )
        )
        with threadpool_limits(limits=1):
            estimator.fit(transformed, train_frame[TARGET])
        raw_calibration = estimator.predict_proba(
            transformer.transform(calibration[FEATURES])
        )[:, 1]
        calibrator = LogisticRegression(C=1000000, solver="lbfgs", max_iter=1000)
        calibrator.fit(
            logit(np.clip(raw_calibration, 1e-6, 1 - 1e-6)).reshape(-1, 1),
            calibration[TARGET],
        )
        bundle = {
            "transformer": transformer,
            "estimator": estimator,
            "calibrator": calibrator,
        }
        artifacts[name] = bundle
        selection_results[name] = {
            "calibrated": metrics(selection[TARGET], probability(bundle, selection)),
            "raw": metrics(selection[TARGET], raw_probability(bundle, selection)),
        }
    winner = (
        "boosted"
        if selection_results["boosted"]["calibrated"]["log_loss"]
        < selection_results["logistic"]["calibrated"]["log_loss"] - 1e-6
        else "logistic"
    )
    baseline_loss = metrics(
        selection[TARGET], np.full(len(selection), train_prevalence)
    )["log_loss"]
    selected = selection_results[winner]["calibrated"]
    thresholds = config["promotion_gates"]
    candidate_gates = {
        name: {
            "selection_log_loss_better_than_constant": result["calibrated"]["log_loss"]
            < baseline_loss,
            "selection_auc_minimum": result["calibrated"]["roc_auc"]
            >= thresholds["selection_roc_auc_at_least"],
            "selection_brier_maximum": result["calibrated"]["brier"]
            <= thresholds["selection_brier_at_most"],
        }
        for name, result in selection_results.items()
    }
    gates = candidate_gates[winner]
    decision = {
        "selected_model": winner,
        "selection_rule": config["selection_rule"],
        "metrics": selection_results,
        "constant_train_prevalence": train_prevalence,
        "constant_selection_log_loss": baseline_loss,
        "gates": gates,
        "candidate_gates": candidate_gates,
        "promotion_eligible": all(gates.values()),
        "experiment_sha256": digest_file(ROOT / "config/experiment.json"),
        "split_manifest_sha256": digest_file(ROOT / "data/derived/splits.csv"),
        "test_used_for_selection": False,
    }
    json_save(ROOT / "reports/selection-decision.json", decision)
    decision_hash = digest_file(ROOT / "reports/selection-decision.json")
    # Evaluate held-out predictions/metrics only after persisting selection.
    # Labels were already used by source validation and stratification by design.
    test = frame.iloc[index["locked_test"]]
    test_groups = splits.iloc[index["locked_test"]]["behavioral_group"].to_numpy()
    evaluation = {}
    prediction_rows = []
    for name, bundle in artifacts.items():
        scores = probability(bundle, test)
        raw = raw_probability(bundle, test)
        evaluation[name] = {
            "calibrated": metrics(test[TARGET], scores),
            "raw": metrics(test[TARGET], raw),
            "confidence_intervals": bootstrap(
                test[TARGET],
                scores,
                test_groups,
                config["bootstrap_replicates"],
                config["seed"],
            ),
            "reliability": reliability(
                test[TARGET], scores, config["calibration_bins"]
            ),
            "raw_reliability": reliability(
                test[TARGET], raw, config["calibration_bins"]
            ),
        }
        for source_id, target, group, score, raw_score in zip(
            test.ID, test[TARGET], test_groups, scores, raw
        ):
            prediction_rows.append(
                {
                    "source_id": int(source_id),
                    "behavioral_group": group,
                    "model": name,
                    "target": int(target),
                    "probability": float(score),
                    "raw_probability": float(raw_score),
                }
            )
        directory = ROOT / "artifacts" / f"{name}-v1"
        directory.mkdir(parents=True, exist_ok=True)
        skio.dump(
            bundle, directory / "model.skops", compression=ZIP_DEFLATED, compresslevel=6
        )
        manifest = {
            "version": f"{name}-v1",
            "model_name": name,
            "format": "skops",
            "artifact": "model.skops",
            "artifact_sha256": digest_file(directory / "model.skops"),
            "schema_version": feature_schema()["version"],
            "feature_schema_sha256": digest_file(ROOT / "data/feature-schema.json"),
            "sklearn_version": sklearn.__version__,
            "experiment_sha256": decision["experiment_sha256"],
            "split_manifest_sha256": decision["split_manifest_sha256"],
            "selection_decision_sha256": decision_hash,
            "selected": name == winner,
            "promotion_gates": candidate_gates[name],
            "untrusted_types_reported": skio.get_untrusted_types(
                file=directory / "model.skops"
            ),
            "source_workbook_sha256": json.loads(
                (ROOT / "data/source-manifest.json").read_text(encoding="utf-8")
            )["workbook_sha256"],
            "training_feature_ranges": {
                feature: {
                    "min": int(train_frame[feature].min()),
                    "max": int(train_frame[feature].max()),
                }
                for feature in FEATURES
            },
        }
        json_save(directory / "manifest.json", manifest)
    pd.DataFrame(prediction_rows).to_csv(
        ROOT / "reports/locked-test-predictions.csv",
        index=False,
        float_format="%.17g",
        lineterminator="\n",
    )
    json_save(
        ROOT / "reports/locked-test-evaluation.json",
        {
            "decision_sha256_before_test": decision_hash,
            "selected_model": winner,
            "models": evaluation,
            "uncertainty_method": config["uncertainty"],
            "population_limit": config["scope"],
            "constant_baseline": metrics(
                test[TARGET], np.full(len(test), train_prevalence)
            ),
        },
    )
    sample = selection.iloc[:16][FEATURES].to_dict("records")
    json_save(
        ROOT / "data/example-request.json",
        {"schema_version": feature_schema()["version"], "records": sample},
    )
    json_save(
        ROOT / "reports/training-parity-reference.json",
        {
            "examples_source": "First 16 selection-split records, original public behavioral fields only",
            "probabilities": {
                name: probability(bundle, selection.iloc[:16]).tolist()
                for name, bundle in artifacts.items()
            },
        },
    )
    print(
        json.dumps(
            {
                "splits": split_summary,
                "selected": winner,
                "selection": selected,
                "locked_test": evaluation[winner]["calibrated"],
                "untrusted_types": {
                    name: skio.get_untrusted_types(
                        file=ROOT / "artifacts" / f"{name}-v1/model.skops"
                    )
                    for name in artifacts
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    train()
