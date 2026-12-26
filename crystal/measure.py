"""Makes a four-question checklist from the training customers and races it against the full model.

python -m crystal.measure
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from model_lab.data import TARGET, read_source

HERE = Path(__file__).parent
CALLS = [100, 200, 300, 500, 750, 1000, 1500, 2000]
# Each question sorts a customer into a group. Group 0 is the safest and always scores nothing.
QUESTIONS = ["now", "before", "paid", "limit", "bill"]
SIZES = [3, 3, 3, 2, 2]


def answers(d):
    before = (d[["PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]] >= 1).sum(axis=1)
    return pd.DataFrame(
        {
            "now": np.select([d.PAY_0 >= 2, d.PAY_0 == 1], [2, 1], 0),
            "before": np.select([before >= 3, before >= 1], [2, 1], 0),
            "paid": np.select([d.PAY_AMT1 == 0, d.PAY_AMT1 <= 1000], [2, 1], 0),
            "limit": (d.LIMIT_BAL <= 80000).astype(int),
            "bill": (d.BILL_AMT1 > 100000).astype(int),
        },
        index=d.index,
    )


def steps(a):
    """One yes or no column for every group except the safest."""
    return np.column_stack([(a[q] == g).to_numpy(float) for q, n in zip(QUESTIONS, SIZES) for g in range(1, n)])


def table(a, late):
    """How many customers gave each set of answers, and how many of them didn't pay."""
    counted = a.assign(late=late).groupby(QUESTIONS).late.agg(["size", "sum"]).reset_index()
    return counted.astype(int).to_numpy().tolist()


def reached(score, late, calls):
    """Customers who wouldn't have paid among the first so many calls. Ties are shared out evenly."""
    left, found = calls, 0.0
    for _, group in sorted(pd.DataFrame({"s": score, "y": late}).groupby("s"), key=lambda x: -x[0]):
        take = min(left, len(group))
        found += group.y.mean() * take
        left -= take
        if not left:
            break
    return found


def main():
    d = read_source().merge(pd.read_csv(HERE.parent / "data/derived/splits.csv"), left_on="ID", right_on="source_id")
    a = answers(d)
    train, test = d.split == "train", d.split == "locked_test"
    weights = LogisticRegression(C=1e6, max_iter=1000).fit(steps(a[train]), d[TARGET][train]).coef_[0]
    points = np.maximum(0, np.round(weights / 0.45)).astype(int)
    guess = pd.read_csv(HERE.parent / "reports/locked-test-predictions.csv")
    ball = guess[guess.model == "boosted"].set_index("source_id").probability.reindex(d.ID[test]).to_numpy()
    late = d[TARGET][test].to_numpy()
    score = steps(a[test]) @ points
    ways = {"ball": ball, "list": score, "now": a.now[test].to_numpy(), "bill": d.BILL_AMT1[test].to_numpy()}
    race = {k: [round(float(reached(v, late, c)), 1) for c in CALLS] for k, v in ways.items()}

    t = d[test].assign(ball=ball, score=score)
    pick = pd.concat([t[t[TARGET] == y].sample(n, random_state=5) for y, n in ((1, 60), (0, 140))]).sort_values("ID")
    people = [
        [int(r.PAY_0), int((r[["PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]] >= 1).sum()), int(r.PAY_AMT1), int(r.BILL_AMT1), int(r.LIMIT_BAL), int(r.score), round(float(r.ball), 3), int(r[TARGET])]
        for _, r in pick.iterrows()
    ]
    data = {
        "customers": len(late), "late": int(late.sum()), "practice": int(train.sum()), "calls": CALLS, "race": race,
        "points": points.tolist(), "train": table(a[train], d[TARGET][train]), "test": table(a[test], late), "people": people,
    }
    (HERE / "data.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(np.round(weights, 2), points, race)


if __name__ == "__main__":
    main()
