import json
from pathlib import Path
import unittest

import numpy as np

from kairos.window_pool import allocate


class Rankings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(
            (
                Path(__file__).resolve().parents[1] / "docs/data/comparison.json"
            ).read_text()
        )

    def test_pooling(self):
        scores = np.arange(21).reshape(7, 3) + np.array([0, 0, 100])
        separate = allocate(scores, 10, False)
        shared = allocate(scores, 10, True)
        # Sum the per-window floors. Rounding the combined volume would give two.
        self.assertEqual(separate.sum(), 0)
        self.assertEqual(shared.sum(), 0)
        win = allocate(scores, 20, True)
        self.assertEqual(win.sum(), 3)
        self.assertEqual(win[:, 2].sum(), 3)
        self.assertEqual(allocate(-scores - 1, 50, True, True).sum(), 0)

    def test_regret(self):
        for suite, entries in self.data["window_pool"].items():
            for pct, group in entries.items():
                for method in group.values():
                    self.assertEqual(
                        method["separate_quota"]["calls"],
                        method["pooled_quota"]["calls"],
                    )
                    for k, v in method.items():
                        self.assertAlmostEqual(sum(v["allocation"]), v["calls"])
                        self.assertAlmostEqual(v["gain"], v["rescues"] - v["harms"])
                        self.assertLessEqual(
                            v["gain"], group["oracle"][k]["gain"] + 1e-6
                        )
                row = self.data["window_intervals"][suite][pct]
                a = group["signed"]
                self.assertAlmostEqual(
                    a["pooled_quota"]["gain"] - a["separate_quota"]["gain"],
                    row["extra"],
                )
                self.assertAlmostEqual(
                    row["extra"], row["constraint"] + row["assignment"]
                )
                self.assertGreaterEqual(row["constraint"], 0)
                self.assertAlmostEqual(row["pp"], 100 * row["extra"] / row["n"])

    def test_factors(self):
        table = self.data["factored"]
        total = 0
        for cohort in ("rotations", "transfer"):
            for block in table[cohort].values():
                self.assertEqual(
                    block["direct"] + block["rescues"] - block["harms"], block["ray"]
                )
                for pct, summary in block["quotas"].items():
                    entries = summary["methods"]
                    self.assertEqual(len(entries), 15 if cohort == "rotations" else 9)
                    for result in entries.values():
                        total += 1
                        self.assertEqual(
                            result["net"], result["rescues"] - result["harms"]
                        )
                        self.assertLessEqual(
                            result["rescues"] + result["harms"], summary["k"]
                        )
                        self.assertEqual(
                            result["relative"],
                            result["net"] - entries["factored"]["net"],
                        )
                        if "ci95_pp" in result:
                            self.assertAlmostEqual(
                                100 * result["relative"] / block["n"],
                                result["relative_pp"],
                            )
                            self.assertEqual(sum(result["folds"]), result["net"])
        self.assertEqual(total, 312)
        main = table["rotations"]["1"]["quotas"]
        self.assertEqual(main["10"]["methods"]["augmented_ridge"]["relative"], -35)
        self.assertEqual(main["20"]["methods"]["augmented_ridge"]["relative"], 11)
