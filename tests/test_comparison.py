"""Cross-check the aggregated study without access to individual examples."""

import json
from pathlib import Path
import unittest


DATA = Path(__file__).resolve().parents[1] / "docs" / "data"
SIZES = ("4b", "9b")
ARMS = {"base", "control", "xyz", "ray"}
DENOMINATORS = {"no_k": 1002, "with_k": 1002, "general": 642}
BENCHMARKS = {
    "CV-Bench-local-all": 2638,
    "BLINK-spatial5-val": 642,
    "ERQA-local-all": 400,
    "MMStar-local-all": 1500,
}


def successes(z, subset):
    if subset == "paired":
        return z["no_k"]["passes"] + z["with_k"]["passes"]
    return z[subset]["passes"]


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = json.loads((DATA / "comparison.json").read_text())

    def check_effect(self, effect, n, delta):
        self.assertEqual(effect["n"], n)
        self.assertEqual(effect["rescues"] - effect["harms"], delta)
        self.assertLessEqual(effect["rescues"] + effect["harms"], n)
        self.assertAlmostEqual(effect["delta_pp"], 100 * delta / n)
        lo, hi = effect["ci95"]
        self.assertTrue(-100 <= lo <= hi <= 100)
        self.assertEqual(effect["draws"], 5000)

    def test_training(self):
        self.assertEqual(set(self.stats["training"]), set(SIZES))
        for size, runs in self.stats["training"].items():
            self.assertEqual(set(runs), ARMS - {"base"})
            for arm, t in runs.items():
                with self.subTest(size=size, arm=arm):
                    world = 4 if size == "9b" else 8 if arm == "control" else 2
                    self.assertEqual(t["world"], world)
                    self.assertEqual(t["world"] * t["micro"] * t["accumulation"], 384)
                    self.assertEqual((t["micro"], t["batch"], t["step"]), (4, 384, 521))
                    self.assertEqual(t["seen"], 200064)
                    self.assertTrue(0 < t["supervised"] < t["tokens"])
                    self.assertAlmostEqual(
                        t["gpu_hours"], t["wall_seconds"] * world / 3600
                    )

    def test_internal_counts_and_routing(self):
        parents = json.loads((DATA / "parents.json").read_text())
        self.assertEqual(set(self.stats["checkpoints"]), set(SIZES))
        for size, runs in self.stats["checkpoints"].items():
            self.assertEqual(set(runs), ARMS)
            self.assertEqual(runs["base"], parents[size])
            for arm, z in runs.items():
                with self.subTest(size=size, arm=arm):
                    for prompt, n in DENOMINATORS.items():
                        q = z[prompt]
                        self.assertEqual(q["n"], n)
                        self.assertTrue(0 <= q["passes"] <= n - q["invalid"] <= n)
                    delta = z["with_k"]["passes"] - z["no_k"]["passes"]
                    self.check_effect(z["effect"], 1002, delta)
                    self.assertEqual(set(z["routing"]), {"5", "10", "20", "50"})
                    for pct, row in z["routing"].items():
                        self.assertEqual(row["k"], 1002 * int(pct) // 100)
                        self.assertAlmostEqual(row["uniform"], row["k"] * delta / 1002)
                        for method in ("signed", "difficulty", "cap"):
                            x = row[method]
                            self.assertAlmostEqual(x["net"], x["rescued"] - x["harmed"])
                            self.assertLessEqual(x["used"], row["k"])
                            if method != "cap":
                                self.assertEqual(x["used"], row["k"])
                    r = z["routing"]["10"]
                    diff = r["signed"]["net"] - r["difficulty"]["net"]
                    self.assertAlmostEqual(r["comparison"]["pp"], 100 * diff / 1002)

    def test_geometry_denominators(self):
        self.assertEqual(set(self.stats["geometry"]), set(SIZES))
        for size, arms in self.stats["geometry"].items():
            self.assertEqual(set(arms), ARMS)
            for arm, m in arms.items():
                c = self.stats["checkpoints"][size][arm]
                self.assertEqual(m["n"], 2004)
                self.assertEqual(m["passes"], successes(c, "paired"))
                self.assertEqual(
                    m["invalid"], c["no_k"]["invalid"] + c["with_k"]["invalid"]
                )
                self.assertGreaterEqual(
                    m["median_valid_rel_xyz"], m["median_valid_rel_z"]
                )
            xyz, ray = arms["xyz"], arms["ray"]
            self.assertEqual(xyz["invalid"] + ray["invalid"], 0)
            relative = 1 - ray["median_valid_ray_l2"] / xyz["median_valid_ray_l2"]
            self.assertEqual(round(100 * relative, 1), 10.9 if size == "4b" else 16.4)
            self.assertEqual(ray["passes"] - xyz["passes"], 9 if size == "4b" else -68)

    def test_change_direction(self):
        self.assertEqual(set(self.stats["contrasts"]), set(SIZES))
        for size, arms in self.stats["contrasts"].items():
            z = self.stats["checkpoints"][size]
            self.assertEqual(set(arms), {"xyz", "ray"})
            for arm, subset in arms.items():
                reference = "xyz" if arm == "ray" else "control"
                sizes = dict(DENOMINATORS, paired=2004)
                self.assertEqual(set(subset), set(sizes))
                for s, n in sizes.items():
                    with self.subTest(size=size, arm=arm, subset=s):
                        delta = successes(z[arm], s) - successes(z[reference], s)
                        self.check_effect(subset[s], n, delta)

    def test_benchmarks(self):
        self.assertEqual(set(self.stats["benchmarks"]), set(SIZES))
        for size, runs in self.stats["benchmarks"].items():
            self.assertEqual(set(runs), ARMS)
            for arm, q in runs.items():
                with self.subTest(size=size, arm=arm):
                    self.assertEqual(set(q["tasks"]), set(BENCHMARKS))
                    for dataset, t in q["tasks"].items():
                        n = BENCHMARKS[dataset]
                        self.assertEqual(t["n"], n)
                        self.assertTrue(0 <= t["right"] <= n - t["invalid"] <= n)
                        self.assertAlmostEqual(t["pct"], 100 * t["right"] / n)
                        wrapped = q["wrapped"]["tasks"][dataset]
                        self.assertEqual(wrapped["n"], n)
                        self.assertEqual(
                            wrapped["invalid"] + wrapped["recovered"], t["invalid"]
                        )
                        self.assertEqual(
                            wrapped["right"] - wrapped["recovered_right"], t["right"]
                        )
                        self.assertAlmostEqual(
                            wrapped["pct"], 100 * wrapped["right"] / n
                        )
                    other = q["wrapped"]
                    self.assertAlmostEqual(
                        other["macro"],
                        sum(t["pct"] for t in other["tasks"].values()) / 4,
                    )
                    mean = sum(t["pct"] for t in q["tasks"].values()) / 4
                    self.assertAlmostEqual(q["macro"], mean)


if __name__ == "__main__":
    unittest.main()
