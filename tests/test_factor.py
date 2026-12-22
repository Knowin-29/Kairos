"""Pairing, censoring, parameter exclusions, and matched comparison checks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from kairos.discordance import augmented, estimate, masked_features, predict, requests
from kairos.vlm.config import sha
from kairos.vlm.contrasts import CELLS, compare
from kairos.vlm.normalize import convert, normalize


class ControlledStudy(unittest.TestCase):
    def test_observable_features(self):
        raw = np.ones((10, 13))
        raw[:, 8:] = np.nan
        flags = np.arange(len(raw)) % 2 == 0
        raw[~flags, 4:8] = np.nan
        fixed = masked_features(raw, flags)
        x = augmented(fixed, np.ones((10, 3)))
        self.assertTrue(np.isfinite(x).all())
        np.testing.assert_equal(x[~flags, 12:14], 0)
        np.testing.assert_equal(x[flags, 12:14], 1)

    def test_sign_and_frequency(self):
        rng = np.random.default_rng(21)
        x = rng.normal(size=(100, 15))
        y = np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (25, 1))
        val = rng.normal(size=(19, 15))
        a, b = [estimate(x, matrix, val) for matrix in (y, y[:, ::-1])]
        np.testing.assert_allclose(a["frequency"], b["frequency"])
        np.testing.assert_allclose(a["factored"], -b["factored"], atol=1e-6)
        np.testing.assert_allclose(a["rescue"] - b["rescue"], a["factored"], atol=1e-6)
        with self.assertRaises(ValueError):
            estimate(x, np.ones_like(y), val)

    def test_heldout_labels(self):
        rng = np.random.default_rng(7)
        # Construct enough disagreements for calibration in a small fixture.
        n = 2500
        x = rng.random((n, 9))
        x[:, 4:6] += 0.4
        x[:, 8] = 1
        fold = np.arange(n) % 5
        z = 2.0 + rng.normal(0, 0.2, (n, 1))
        ray = x[:, :2] - 0.5 + rng.normal(0, 0.05, (n, 2))
        y = np.column_stack([ray * z, z, ray])
        a = predict(x, y, fold, 0, 1, x[:8])
        y[fold == 0] = np.nan
        b = predict(x, y, fold, 0, 1, x[:8])
        np.testing.assert_equal(a[0], b[0])
        for field in a[1]:
            np.testing.assert_equal(a[1][field], b[1][field])
        with self.assertRaises(ValueError):
            predict(x, y, fold, 0, 0, x[:0])

    def test_quota_ties(self):
        folds = np.array([0] * 22 + [1] * 19)
        w = requests(np.ones(41), folds, 10)
        np.testing.assert_allclose(w[:22], 2 / 22)
        np.testing.assert_allclose(w[22:], 1 / 19)

    def test_clustered_interaction(self):
        roster = [dict(id=i, images=[str(i // 2)], task="m") for i in range(12)]
        flags = {k: {i: [int(k == CELLS[1])] * 4 for i in range(12)} for k in CELLS}
        rec = compare(roster, flags, 50)
        self.assertEqual(rec["components"], 6)
        for name in ("interaction", "training_current"):
            self.assertEqual(rec["contrasts"][name]["strict"]["ci95"], [100, 100])
        del flags[CELLS[2]][4]
        with self.assertRaises(ValueError):
            compare(roster, flags, 50)

    def test_rewrite(self):
        row = dict(
            id="sample",
            messages=[
                dict(
                    role="user",
                    content="<image>\nQuestion: Select a shape.\nChoices:\nA. Square\nB. Disk\nAnswer with the letter.",
                ),
                dict(role="assistant", content="Answer: B"),
            ],
        )
        output = normalize(row)
        self.assertEqual(output["messages"][1]["content"], "B")
        self.assertTrue(
            output["messages"][0]["content"].startswith(
                "<image>\nSelect a shape.\nA. Square\nB. Disk\n"
            )
        )
        self.assertTrue(
            output["messages"][0]["content"].endswith(
                "from [A, B]. No words, punctuation or explanation."
            )
        )
        self.assertEqual(row["messages"][1]["content"], "Answer: B")
        row["messages"][1]["content"] = "Answer: C"
        with self.assertRaises(ValueError):
            normalize(row)
        row["messages"][0]["content"] = "Select\nA. Square\nB. Disk"
        with self.assertRaises(ValueError):
            normalize(row)

    def test_private_tree(self):
        row = dict(
            id="sample",
            messages=[
                dict(role="user", content="Count the discs."),
                dict(role="assistant", content="b"),
            ],
        )
        with TemporaryDirectory() as folder:
            src, dst = Path(folder) / "input", Path(folder) / "output"
            src.mkdir()
            manifest = dict(inputs={}, order="trial")
            for k in ("xyz", "ray", "common", "control", "general"):
                f = src / (k + ".jsonl")
                f.write_text(json.dumps(row) + "\n")
                if k == "general":
                    row["messages"][0][
                        "content"
                    ] += "\nChoices:\nA. One\nB. Two\nAnswer with the letter."
                    row["messages"][1]["content"] = "Answer: A"
                    with f.open("a") as fp:
                        fp.write(json.dumps(row) + "\n")
                manifest["inputs"][f.name] = sha(f)
            (src / "manifest.json").write_text(json.dumps(manifest))
            self.assertEqual(convert(src, dst), {"general": 1})
            self.assertTrue((dst / "xyz.jsonl").is_symlink())
            self.assertFalse((dst / "general.jsonl").is_symlink())
            for k, v in manifest["inputs"].items():
                self.assertEqual(sha(src / k), v)
            lines = (dst / "general.jsonl").read_text().splitlines()
            self.assertEqual(
                [json.loads(r)["messages"][1]["content"] for r in lines], ["b", "A"]
            )
            with self.assertRaises(FileExistsError):
                convert(src, dst)
