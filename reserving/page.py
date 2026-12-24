"""Write the small data file the browser page reads."""

import json

import numpy as np

from .backtest import REPORTS, ROOT, estimators, markets, outcome, spread
from .data import LINES, latest, load
from .methods import pattern, to_final

AGE = np.arange(10)


def path(book, market, k, final):
    """Expected claims at every future age, on the way to the estimated final cost."""
    seen = 1 / to_final(pattern(book, "reported", market, k), market[1])
    now = latest(book.reported)
    start = seen[9 - AGE]
    gap = np.where(np.abs(1 - start) < 1e-9, 1, 1 - start)
    share = (seen[None, :] - start[:, None]) / gap[:, None]
    return now[:, None] + (final - now)[:, None] * share


def build():
    choice = json.loads((REPORTS / "choice.json").read_text(encoding="utf-8"))
    test = json.loads((REPORTS / "test.json").read_text(encoding="utf-8"))
    books = load(2007)
    market = markets(books)
    method = estimators()[choice["chosen"]]
    k = float(choice["chosen"].rsplit("-", 1)[1])
    error = spread(books) * choice["range_multiplier"]
    rows = []
    for book, width in zip(books, error):
        final = method(book, market[book.line])
        guess = path(book, market[book.line]["reported"], k, final)
        paid = latest(book.paid).sum()
        since = [
            sum(book.paid[i, min(9, 9 - i + t)] for i in range(10)) - paid
            for t in range(10)
        ]
        ints = lambda values: [int(round(float(v))) for v in values]
        rows.append(
            {
                "name": book.name,
                "line": book.line,
                "seen": ints(book.reported.ravel()),
                "guess": ints(guess[i, j] for i in AGE for j in AGE if i + j > 9),
                "held": int(round(latest(book.booked).sum() - paid)),
                "estimate": int(round(final.sum() - paid)),
                "range": int(round(width)),
                "needed": int(round(outcome(book).sum() - paid)),
                "paid": ints(since),
            }
        )
    page = {
        "lines": LINES,
        "multiplier": choice["range_multiplier"],
        "choice": {k: choice[k] for k in ("insurers", "textbook_coverage")},
        "test": {k: v for k, v in test.items() if k != "every_method"},
        "insurers": rows,
    }
    out = ROOT / "web/reserves/data.json"
    out.write_text(
        json.dumps(page, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
    )
    return {"insurers": len(rows), "bytes": out.stat().st_size}
