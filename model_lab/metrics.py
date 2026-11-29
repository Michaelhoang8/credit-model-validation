"""Probabilistic metrics, reliability bins and group bootstrap uncertainty."""

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    roc_auc_score,
)


def metrics(y, probability):
    y = np.asarray(y)
    probability = np.asarray(probability, dtype=float)
    if (
        y.ndim != 1
        or probability.ndim != 1
        or not len(y)
        or len(y) != len(probability)
        or not np.isin(y, [0, 1]).all()
        or not np.isfinite(probability).all()
        or np.any((probability < 0) | (probability > 1))
    ):
        raise ValueError("Probability vector invalid")
    return {
        "rows": len(y),
        "positives": int(y.sum()),
        "prevalence": float(y.mean()),
        "roc_auc": float(roc_auc_score(y, probability)),
        "average_precision": float(average_precision_score(y, probability)),
        "brier": float(brier_score_loss(y, probability)),
        "log_loss": float(log_loss(y, probability, labels=[0, 1])),
    }


def reliability(y, probability, bins=10):
    y = np.asarray(y)
    probability = np.asarray(probability)
    if (
        y.ndim != 1
        or probability.ndim != 1
        or not len(y)
        or len(y) != len(probability)
        or not np.isin(y, [0, 1]).all()
        or not np.isfinite(probability).all()
        or np.any((probability < 0) | (probability > 1))
        or not isinstance(bins, int)
        or bins < 1
    ):
        raise ValueError("Invalid reliability input or bin count")
    assignments = np.minimum((probability * bins).astype(int), bins - 1)
    result = []
    for index in range(bins):
        mask = assignments == index
        count = int(mask.sum())
        if not count:
            result.append(
                {
                    "bin": index,
                    "lower": index / bins,
                    "upper": (index + 1) / bins,
                    "count": 0,
                    "mean_prediction": None,
                    "observed_rate": None,
                    "wilson_lower": None,
                    "wilson_upper": None,
                }
            )
            continue
        observed = float(y[mask].mean())
        z = 1.959963984540054
        denominator = 1 + z * z / count
        center = (observed + z * z / (2 * count)) / denominator
        half = (
            z
            * np.sqrt(observed * (1 - observed) / count + z * z / (4 * count * count))
            / denominator
        )
        result.append(
            {
                "bin": index,
                "lower": index / bins,
                "upper": (index + 1) / bins,
                "count": count,
                "mean_prediction": float(probability[mask].mean()),
                "observed_rate": observed,
                "wilson_lower": max(0, float(center - half)),
                "wilson_upper": min(1, float(center + half)),
            }
        )
    return result


def bootstrap(y, probability, groups, repetitions=300, seed=3502026):
    groups = np.asarray(groups)
    y = np.asarray(y)
    probability = np.asarray(probability)
    unique, inverse = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(inverse == index) for index in range(len(unique))]
    generator = np.random.default_rng(seed)
    draws = []
    for _ in range(repetitions):
        indices = np.concatenate(
            [
                members[index]
                for index in generator.integers(0, len(unique), len(unique))
            ]
        )
        if len(np.unique(y[indices])) < 2:
            continue
        draws.append(metrics(y[indices], probability[indices]))
    if len(draws) < repetitions * 0.95:
        raise ValueError("Too many single-class bootstrap draws")
    return {
        name: {
            "lower": float(np.quantile([row[name] for row in draws], 0.025)),
            "upper": float(np.quantile([row[name] for row in draws], 0.975)),
        }
        for name in ["roc_auc", "average_precision", "brier", "log_loss"]
    }
