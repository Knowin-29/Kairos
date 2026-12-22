"""Reconcile each published cell, training contrast and physical verdict."""

import json
from pathlib import Path
import statistics
import unittest

from kairos.vlm.contrasts import CELLS, CONTRASTS, FIELDS


class LetterStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "docs/data/comparison.json"
        cls.study = json.loads(path.read_text())["training_format"]
        cls.panel = cls.study["multiple_choice"]

    def test_matched_training(self):
        design = self.study["training"]
        self.assertEqual(design["examples"], design["steps"] * design["full_batch"])
        self.assertEqual(
            design["workers"] * design["accumulation"] * design["micro"], 384
        )
        runs = design["last"]
        for name, delta in design["token_deltas"].items():
            self.assertEqual(runs["format"][name] - runs["control"][name], delta)
        self.assertEqual(design["token_deltas"]["supervised"], -2 * design["changed"])

    def test_macro_contrasts(self):
        p = self.panel
        for prefix, group in [("", "full"), ("complete_", "filtered")]:
            for cell in CELLS:
                tables = p["cells"][cell]["tasks"].values()
                self.assertEqual(sum(z[prefix + "n"] for z in tables), p[group]["n"])
                fields = (
                    ["free", "invalid", "wrapped", "choice"]
                    if prefix
                    else ["passes", "invalid", "wrapped_right", "choice_right"]
                )
                for key, name in zip(FIELDS, fields, strict=True):
                    pct = statistics.mean(
                        100 * z[prefix + name] / z[prefix + "n"] for z in tables
                    )
                    value = 100 - pct if key == "valid" else pct
                    self.assertAlmostEqual(
                        p["cells"][cell]["means"][prefix + key], value
                    )
            for name, weights in CONTRASTS.items():
                for key in FIELDS:
                    values = [p["cells"][c]["means"][prefix + key] for c in CELLS]
                    expected = sum(x * y for x, y in zip(values, weights, strict=True))
                    actual = p[group]["contrasts"][name][key]
                    self.assertAlmostEqual(expected, actual["pp"])
                    self.assertLessEqual(actual["ci95"][0], actual["ci95"][1])
        self.assertEqual(p["cells"]["format-current"]["shapes"], {"bare": 5180})
        self.assertAlmostEqual(
            p["full"]["contrasts"]["training_current"]["strict"]["pp"],
            61.391755,
            places=5,
        )

    def test_aggregate_replay(self):
        flips = self.study["flips"]
        self.assertEqual(len(flips), 12)
        for row in flips:
            first = row["first"] <= row["threshold"]
            self.assertNotEqual(first, row["second"] <= row["threshold"])
            self.assertEqual(first, row["replay"])
        self.assertEqual(sum(r["margin"] == 0 for r in flips), 9)
        cells = self.study["spatial"]
        self.assertEqual(sum(v["total"]["n"] for v in cells.values()), 1332)
        for col in ("12", "13", "23"):
            r = self.study["replay"]
            self.assertEqual(
                r["n"], r[col + "same_verdict"] + r[col + "gain"] + r[col + "loss"]
            )
        for cell in cells.values():
            groups = cell["groups"]
            self.assertEqual(len(groups), 6)
            self.assertEqual(
                sum(q["primary_pass"] for q in groups.values()),
                cell["total"]["primary_pass"],
            )
        loc = self.study["locations"]
        for subset, v in loc["contrast"].items():
            before, after = [
                loc[k]["metrics"][subset]["passes"] for k in ("control", "format")
            ]
            self.assertEqual(after - before, v["rescues"] - v["harms"])
            self.assertAlmostEqual(100 * (after - before) / v["n"], v["delta_pp"])
