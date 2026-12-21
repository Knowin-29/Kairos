"""Verify public aggregates and the accounting identities used by the demos."""

import itertools
import unittest

import numpy as np

from kairos.budget import audit, envelope, expected_gain
from kairos.report import PUBLIC, RATES, read


class AccountingTests(unittest.TestCase):
    def test_bounds_against_enumeration(self):
        for z in itertools.product((-1, 0, 1), repeat=5):
            cap = 0
            for k in range(6):
                best = max(map(sum, itertools.combinations(z, k)))
                cap = max(best, cap)
                self.assertEqual(envelope(5, z.count(1), z.count(-1), k), (best, cap))

    def test_ties_and_loss_decomposition(self):
        a = [0, 1, 1, 0, 1]
        b = [1, 0, 1, 1, 1]
        result = audit(a, b, [1, 1, -1, 0, -2], 1)
        self.assertEqual(result["quota"]["rescues"], 0.5)
        self.assertEqual(result["quota"]["harms"], 0.5)
        for k in range(len(a) + 1):
            out = audit(a, b, [1, 1, -1, 0, -2], k)
            for name in ("quota", "cap"):
                rec = out[name]
                terms = [
                    rec[f] for f in ["forced_harms", "missed_capacity", "ranking_loss"]
                ]
                self.assertAlmostEqual(out["best_cap"] - rec["net"], sum(terms))
                self.assertTrue(all(t >= 0 for t in terms))
        self.assertEqual(out["cap"]["used"], 2)

    def test_expected_gain_list(self):
        self.assertEqual(expected_gain([3, 2, 2], 2, [1, 0, -1]), 0.5)
        with self.assertRaises(ValueError):
            expected_gain([1, 2], 1, [1])

    def test_invalid_inputs(self):
        for counts in [(3, 2, 2, 1), (2, -1, 0, 1), (3, 1, 1, 4), (3, 1, 1, 0.5)]:
            with self.assertRaises(ValueError):
                envelope(*counts)
        for triples in [([2], [1], [0]), ([0], [], [1]), ([0], [1], [np.nan])]:
            with self.assertRaises(ValueError):
                audit(*triples, 1)

    def test_snapshot(self):
        d = read(PUBLIC)
        for suite in ["room", "bowl"]:
            rec = d[suite]
            self.assertTrue(rec["same_as_rule"])
            for w in rec["windows"]:
                self.assertEqual(
                    w["passes"][2] - w["passes"][0], w["rescues"] - w["harms"]
                )
            for row in rec["budgets"]:
                self.assertEqual(
                    row["saved"], row["avoided_harms"] - row["forgone_rescues"]
                )
                self.assertAlmostEqual(
                    row["pp"], 100 * row["saved"] / (3 * rec["n"]), places=6
                )
                self.assertEqual(row["saved"], row["cap"] - row["quota"])
        room = d["room"]["budgets"][-1]
        self.assertEqual((room["allowed"] - room["used"], room["saved"]), (135, 78))
        geo = d["geometry"]
        self.assertEqual(tuple(r["pct"] for r in geo["budgets"]), RATES)
        for r in geo["budgets"]:
            for method in ["signed", "difficulty"]:
                terms = r[method]
                self.assertEqual(terms["used"], r["k"])
                self.assertEqual(terms["rescues"] - terms["harms"], terms["net"])
            self.assertEqual(
                r["advantage"], r["signed"]["net"] - r["difficulty"]["net"]
            )
        self.assertEqual(
            geo["budgets"][1]["advantage"], sum(geo["comparison"]["by_fold"])
        )
