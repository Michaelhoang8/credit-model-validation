"""Choose a method on one decade, then test it once on the next.

    python -m reserving choose   # looks at 1988-1997 claims and how they ended
    python -m reserving test     # applies that choice, unchanged, to 1998-2007

`test` refuses to run without a recorded choice, so the second decade cannot
quietly influence the first.
"""

import json
from pathlib import Path

import numpy as np

from .data import LINES, latest, load
from .methods import blend, cape_cod, chain_ladder, industry, mack_error

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/reserving"
CREDIBILITY = (0, 1_000, 3_000, 10_000, 30_000, 100_000, 300_000)
LEVEL = 0.8

NAMES = {
    "booked": "What the insurer set aside",
    "paid-ladder": "Chain ladder on payments",
    "reported-ladder": "Chain ladder on reported claims",
    "paid-cape-cod": "Cape Cod on payments",
    "reported-cape-cod": "Cape Cod on reported claims",
}


def estimators():
    out = {"booked": lambda b, m: latest(b.booked)}
    for kind in ("paid", "reported"):
        out[f"{kind}-ladder"] = lambda b, m, k=kind: chain_ladder(b, k, m[k])
        out[f"{kind}-cape-cod"] = lambda b, m, k=kind: cape_cod(b, k, m[k])
        for c in CREDIBILITY:
            out[f"{kind}-blend-{c}"] = lambda b, m, k=kind, c=c: blend(b, k, m[k], c)
    return out


def markets(books):
    return {
        line: {
            kind: industry([b for b in books if b.line == line], kind)
            for kind in ("paid", "reported")
        }
        for line in LINES
    }


def outcome(book):
    """The insurer's own final view, ten years in. Never call this while estimating."""
    return book.booked[:, 9]


def scorecard(books, method):
    market = markets(books)
    paid = np.array([latest(b.paid).sum() for b in books])
    premium = np.array([b.premium.sum() for b in books])
    held = np.array([method(b, market[b.line]).sum() for b in books]) - paid
    need = np.array([outcome(b).sum() for b in books]) - paid
    miss = np.abs(held - need) / premium
    return (
        {
            "typical_miss": float(np.median(miss)),
            "average_miss": float(miss.mean()),
            "dollar_miss": float(np.abs(held - need).sum() / np.abs(need).sum()),
            "total_ratio": float(held.sum() / need.sum()),
            "short_share": float((held < need).mean()),
        },
        held,
        need,
    )


def spread(books):
    market = markets(books)
    return np.array(
        [mack_error(b.reported, market[b.line]["reported"][1]) for b in books]
    )


def choose():
    books = load(1997)
    scores = {name: scorecard(books, m)[0] for name, m in estimators().items()}
    models = {k: v for k, v in scores.items() if k != "booked"}
    best = min(models, key=lambda k: models[k]["typical_miss"])
    _, held, need = scorecard(books, estimators()[best])
    error = spread(books)
    # Mack's formula assumes the pattern itself is right. Stretch it until the
    # stated share of these insurers really does fall inside.
    ratio = np.abs(need - held) / error
    record = {
        "rule": "Lowest median miss, as a share of ten years of premium",
        "evaluated": 1997,
        "insurers": len(books),
        "chosen": best,
        "range_level": LEVEL,
        "range_multiplier": float(np.quantile(ratio, LEVEL)),
        "textbook_multiplier": 1.2816,
        "textbook_coverage": float((ratio <= 1.2816).mean()),
        "scores": scores,
    }
    write("choice.json", record)
    return record


def test():
    path = REPORTS / "choice.json"
    if not path.exists():
        raise SystemExit("Run `python -m reserving choose` first")
    choice = json.loads(path.read_text(encoding="utf-8"))
    books = load(2007)
    methods = estimators()
    chosen = methods[choice["chosen"]]
    score, held, need = scorecard(books, chosen)
    booked, own, _ = scorecard(books, methods["booked"])
    error = spread(books)
    ratio = np.abs(need - held) / error
    rng = np.random.default_rng(20260101)
    premium = np.array([b.premium.sum() for b in books])
    gap = (np.abs(own - need) - np.abs(held - need)) / premium
    draws = [np.median(rng.choice(gap, len(gap))) for _ in range(4000)]
    result = {
        "evaluated": 2007,
        "insurers": len(books),
        "chosen": choice["chosen"],
        "score": score,
        "booked": booked,
        "model_closer_share": float((gap > 0).mean()),
        "median_gain_interval": [float(x) for x in np.quantile(draws, [0.025, 0.975])],
        "range_coverage": float((ratio <= choice["range_multiplier"]).mean()),
        "textbook_coverage": float((ratio <= choice["textbook_multiplier"]).mean()),
        "every_method": {k: scorecard(books, m)[0] for k, m in methods.items()},
        "by_line": {
            line: {
                "insurers": int(pick.sum()),
                "needed": float(need[pick].sum()),
                "booked": float(own[pick].sum()),
                "model": float(held[pick].sum()),
                "booked_miss": float(np.median((np.abs(own - need) / premium)[pick])),
                "model_miss": float(np.median((np.abs(held - need) / premium)[pick])),
            }
            for line in LINES
            for pick in [np.array([b.line == line for b in books])]
        },
    }
    write("test.json", result)
    return result


def write(name, value):
    REPORTS.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2) + "\n"
    (REPORTS / name).write_text(text, encoding="utf-8", newline="\n")
