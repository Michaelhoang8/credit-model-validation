import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from reserving import backtest, page
from reserving.data import FILE, KNOWN, latest, load
from reserving.methods import chain_ladder, factors, mack_error, to_final

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/reserving"

# Taylor and Ashe (1983), the example Mack used in his 1993 paper.
TAYLOR_ASHE = """
357848 1124788 1735330 2218270 2745596 3319994 3466336 3606286 3833515 3901463
352118 1236139 2170033 3353322 3799067 4120063 4647867 4914039 5339085
290507 1292306 2218525 3235179 3985995 4132918 4628910 4909315
310608 1418858 2195047 3757447 4029929 4381982 4588268
443160 1136350 2128333 2897821 3402672 3873311
396132 1333217 2180715 2985752 3691712
440832 1288463 2419861 3483130
359480 1421128 2864498
376686 1363294
344014"""


def published():
    table = np.full((10, 10), np.nan)
    for i, row in enumerate(TAYLOR_ASHE.strip().splitlines()):
        values = [float(v) for v in row.split()]
        table[i, : len(values)] = values
    return table


class PublishedAnswers(unittest.TestCase):
    def test_chain_ladder_matches_the_paper(self):
        table = published()
        final = latest(table) * to_final(factors(table)[0], 1.0)[9 - np.arange(10)]
        self.assertAlmostEqual((final - latest(table)).sum(), 18_680_856, delta=1)

    def test_error_matches_the_paper(self):
        self.assertAlmostEqual(mack_error(published()), 2_447_095, delta=1)


class HonestTest(unittest.TestCase):
    def test_no_method_can_see_the_future(self):
        books = load(2007)
        hide = lambda t: np.where(KNOWN, t, np.nan)
        blind = [
            replace(
                b,
                paid=hide(b.paid),
                reported=hide(b.reported),
                booked=hide(b.booked),
            )
            for b in books
        ]
        real, dark = backtest.markets(books), backtest.markets(blind)
        for name, method in backtest.estimators().items():
            for b, d in zip(books[::9], blind[::9]):
                np.testing.assert_allclose(
                    method(b, real[b.line]), method(d, dark[d.line]), err_msg=name
                )
        np.testing.assert_allclose(backtest.spread(books), backtest.spread(blind))

    def test_choice_came_from_the_first_decade_only(self):
        choice = json.loads((REPORTS / "choice.json").read_text(encoding="utf-8"))
        self.assertEqual(choice["evaluated"], 1997)
        models = {k: v for k, v in choice["scores"].items() if k != "booked"}
        best = min(models, key=lambda k: models[k]["typical_miss"])
        self.assertEqual(choice["chosen"], best)

    def test_retained_results_can_be_recomputed(self):
        saved = json.loads((REPORTS / "test.json").read_text(encoding="utf-8"))
        method = backtest.estimators()[saved["chosen"]]
        score, held, need = backtest.scorecard(load(2007), method)
        for key, value in saved["score"].items():
            self.assertAlmostEqual(score[key], value, places=9)
        choice = json.loads((REPORTS / "choice.json").read_text(encoding="utf-8"))
        inside = np.abs(need - held) <= choice["range_multiplier"] * backtest.spread(
            load(2007)
        )
        self.assertAlmostEqual(inside.mean(), saved["range_coverage"], places=9)


class Data(unittest.TestCase):
    def test_file_is_the_recorded_snapshot(self):
        source = json.loads(
            (ROOT / "data/reserves/source.json").read_text(encoding="utf-8")
        )
        digest = hashlib.sha256(FILE.read_bytes()).hexdigest()
        self.assertEqual(digest, source["sha256"])

    def test_page_shows_the_same_numbers(self):
        shown = json.loads(
            (ROOT / "web/reserves/data.json").read_text(encoding="utf-8")
        )
        books = load(2007)
        self.assertEqual(len(shown["insurers"]), len(books))
        for row, book in zip(shown["insurers"], books):
            self.assertEqual((row["name"], row["line"]), (book.name, book.line))
            need = backtest.outcome(book).sum() - latest(book.paid).sum()
            self.assertAlmostEqual(row["needed"], need, delta=1)
            self.assertEqual(row["paid"][0], 0)
            self.assertEqual(len(row["guess"]), 45)

    def test_guess_ends_at_the_estimate(self):
        books = load(2007)
        market = backtest.markets(books)
        for book in books[::25]:
            m = market[book.line]["reported"]
            final = chain_ladder(book, "reported", m)
            route = page.path(book, m, 1000.0, final)
            np.testing.assert_allclose(
                route[np.arange(10), 9 - np.arange(10)], latest(book.reported)
            )


if __name__ == "__main__":
    unittest.main()
