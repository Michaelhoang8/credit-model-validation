"""Load the claims file into one 10 x 10 table per insurer and line of business.

Rows are accident years, columns are ages (1 = the year of the accident).
`known` marks what an insurer could see on the evaluation date. Everything else
is the future, and only `scorecard` in backtest.py is allowed to look at it.
"""

import csv
import gzip
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parents[1] / "data/reserves/schedule-p.csv.gz"
LINES = {
    "ppauto": "Personal auto",
    "comauto": "Commercial auto",
    "wkcomp": "Workers' compensation",
    "othliab": "General liability",
    "medmal": "Medical malpractice",
    "prodliab": "Product liability",
}
KNOWN = np.add.outer(np.arange(10), np.arange(10)) <= 9


@dataclass(frozen=True)
class Book:
    """One insurer's claims in one line, in thousands of US dollars."""

    line: str
    code: int
    name: str
    premium: np.ndarray  # earned, net of reinsurance, per accident year
    paid: np.ndarray  # cumulative
    reported: np.ndarray  # paid plus adjusters' estimates on open claims
    booked: np.ndarray  # reported plus the insurer's allowance for the unknown


def latest(table):
    """The newest known value for each accident year."""
    return table[np.arange(10), 9 - np.arange(10)]


@lru_cache(maxsize=None)
def load(evaluated):
    """Every insurer with ten full years of business, as of the end of `evaluated`."""
    rows = {}
    with gzip.open(FILE, "rt", encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            if int(r["book"]) == evaluated:
                rows.setdefault((r["line"], int(r["code"]), r["name"]), []).append(r)
    books = []
    for (line, code, name), cells in rows.items():
        table = {k: np.zeros((10, 10)) for k in ("premium", "paid", "incurred", "bulk")}
        for r in cells:
            for k, t in table.items():
                t[int(r["year"]) - evaluated + 9, int(r["age"]) - 1] = float(r[k])
        book = Book(
            line,
            code,
            name,
            table["premium"][:, 0],
            table["paid"],
            table["incurred"] - table["bulk"],
            table["incurred"],
        )
        # Judged only on what was visible at the time: business written and claims
        # seen in every year, and enough of it for a pattern to mean something.
        seen = np.where(KNOWN, book.reported, 1)
        if (
            (book.premium > 0).all()
            and (seen > 0).all()
            and latest(book.paid).min() >= 0
            and latest(book.booked).sum() - latest(book.paid).sum() >= 1000
        ):
            books.append(book)
    return tuple(sorted(books, key=lambda b: (b.line, b.code)))
