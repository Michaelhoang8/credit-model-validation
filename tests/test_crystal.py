import json
import unittest

import numpy as np
import pandas as pd

from crystal import measure


class Checklist(unittest.TestCase):
    def test_answers(self):
        row = {"PAY_0": 2, "PAY_2": 1, "PAY_3": 0, "PAY_4": -1, "PAY_5": 0, "PAY_6": 0, "PAY_AMT1": 0, "LIMIT_BAL": 80000, "BILL_AMT1": 100000}
        self.assertEqual(measure.answers(pd.DataFrame([row])).iloc[0].tolist(), [2, 1, 2, 1, 0])

    def test_ties_are_shared(self):
        self.assertAlmostEqual(measure.reached(np.array([1, 1, 1, 1, 0]), np.array([1, 0, 0, 1, 1]), 2), 1.0)
        self.assertAlmostEqual(measure.reached(np.array([1, 1, 1, 1, 0]), np.array([1, 0, 0, 1, 1]), 5), 3.0)

    def test_the_model_count_matches_a_plain_sort(self):
        kept = json.loads((measure.HERE / "data.json").read_text())
        guess = pd.read_csv(measure.HERE.parent / "reports/locked-test-predictions.csv")
        ranked = guess[guess.model == "boosted"].sort_values("probability", ascending=False).target
        for calls, found in zip(kept["calls"], kept["race"]["ball"]):
            self.assertLessEqual(abs(ranked.head(calls).sum() - found), 1.5)
        self.assertEqual((len(ranked), ranked.sum()), (kept["customers"], kept["late"]))


if __name__ == "__main__":
    unittest.main()
