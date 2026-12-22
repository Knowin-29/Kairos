"""Reconcile both prompt versions and all denominators from published counts."""

import json
from pathlib import Path
import statistics
import unittest

from kairos.vlm.protocol import ENDING
from kairos.vlm.score import multiple_choice

SIZES = ("4b", "9b")
ARMS = {"base", "control", "xyz", "ray"}
TASKS = {
    "CV-Bench-local-all": (2638, 2638),
    "BLINK-spatial5-val": (642, 642),
    "ERQA-local-all": (400, 398),
    "MMStar-local-all": (1500, 1320),
}


class ExternalStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = Path(__file__).resolve().parents[1] / "docs/data/comparison.json"
        data = json.loads(snapshot.read_text())
        cls.original = data["benchmarks"]
        cls.repeat = data["external"]
        cls.physical = data["spatial_counts"]

    def test_spatial_denominators(self):
        for size in SIZES:
            self.assertEqual(set(self.physical[size]), ARMS)
            for counts in self.physical[size].values():
                self.assertEqual(len(counts), 6)
                self.assertEqual(sum(n for _, n in counts.values()), 148)
                self.assertTrue(all(0 <= hits <= n for hits, n in counts.values()))

    def test_full_and_filtered(self):
        self.assertEqual(self.repeat["protocol"], "paired-option-v2")
        models = self.repeat["models"]
        self.assertEqual(set(models), set(SIZES))
        for size in SIZES:
            self.assertEqual(set(models[size]), ARMS)
            for arm, row in models[size].items():
                tasks = row["tasks"]
                self.assertEqual(set(tasks), set(TASKS))
                for task, item in tasks.items():
                    with self.subTest(size=size, arm=arm, task=task):
                        self.assertEqual((item["n"], item["complete_n"]), TASKS[task])
                        self.assertEqual(
                            self.repeat["roster"][task]["complete_items"],
                            item["complete_n"],
                        )
                        for prefix in ("", "complete_"):
                            n = item[prefix + "n"]
                            strict = item[prefix + "free"]
                            formatted = item[prefix + "wrapped"]
                            self.assertTrue(0 <= strict <= formatted <= n)
                            self.assertTrue(0 <= item[prefix + "choice"] <= n)
                            bad = item[prefix + "invalid"]
                            unreadable = item[prefix + "wrapped_invalid"]
                            self.assertTrue(0 <= unreadable <= bad <= n)
                            self.assertLessEqual(strict, n - bad)
                            self.assertLessEqual(formatted, n - unreadable)
                            self.assertLessEqual(formatted - strict, bad - unreadable)
                        self.assertEqual(
                            item["free"] - item["old"], item["fixed"] - item["lost"]
                        )
                        self.assertEqual(
                            item["choice"] - item["wrapped"],
                            item["option_only"] - item["format_only"],
                        )
                        orig = self.original[size][arm]["tasks"][task]
                        self.assertEqual(item["old"], orig["right"])
                        self.assertEqual(item["old_invalid"], orig["invalid"])
                        for key in ("free", "wrapped", "choice"):
                            diff = item[key] - item["complete_" + key]
                            self.assertTrue(0 <= diff <= item["n"] - item["complete_n"])
                for key, macro in row["means"].items():
                    n = "complete_n" if key.startswith("complete_") else "n"
                    self.assertAlmostEqual(
                        macro,
                        statistics.mean(100 * x[key] / x[n] for x in tasks.values()),
                    )
                self.assertEqual(sum(row["free_shapes"].values()), 5180)

    def test_zero_reconstruction(self):
        row = self.repeat["models"]["4b"]["control"]
        cols = ("old", "legacy_single", "legacy_listed", "legacy_matched")
        hits = tuple(sum(x[k] for x in row["tasks"].values()) for k in cols)
        self.assertEqual(hits, (0, 3953, 3947, 2683))
        self.assertEqual(row["free_shapes"]["bare"], 131)
        self.assertEqual(row["free_shapes"]["prefix"], 5010)

    def test_absent_choice_and_truncation(self):
        values = ("Answer: C", "Answer: (B)", "B", "B. shape")
        roster, keys, replies = [], {}, {}
        for i, value in enumerate(values):
            prompt = "<image>\nPick one.\n(A) red\n(B) blue\n" + ENDING
            roster.append(dict(id=i, task="BLINK", messages=[dict(content=prompt)]))
            keys[i] = dict(task="BLINK", answer="B")
            replies[i] = dict(
                text=value, truncated=i == 2, codes="AB", choice="A", logits=[1, 1]
            )
        row = multiple_choice(replies, keys, roster)["tasks"]["BLINK"]
        self.assertEqual((row["invalid"], row["wrapped_invalid"]), (4, 3))
        self.assertEqual(
            (row["passes"], row["wrapped_right"], row["choice_right"]), (0, 1, 0)
        )
        self.assertEqual(row["ties"], 4)
        self.assertEqual(row["uniform_choice"], 2)
