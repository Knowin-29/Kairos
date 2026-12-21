import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from kairos import demo, geometry, intervals
from kairos.budget import expected_gain, top
from kairos.core import (
    apply_kairos_group,
    calibrate_kairos_group,
    fit_ridge_flip,
    predict_flip,
)
from kairos.events import context, settled


class BudgetTests(unittest.TestCase):
    def test_boundary_ties(self):
        x = np.array([3, 2, 2, 0, -1])
        np.testing.assert_allclose(top(x, 2), [1, 0.5, 0.5, 0, 0])
        np.testing.assert_allclose(top(x, 4, True), [1, 1, 1, 0, 0])
        self.assertEqual(expected_gain(x, 2, np.array([1, 1, -1, 0, 0.0])), 1)

    def test_empty_and_invalid_quota(self):
        np.testing.assert_equal(top([], 0), np.zeros(0))
        for x, k in [([1], 2), ([1], -1), ([np.nan], 1)]:
            with self.assertRaises(ValueError):
                top(x, k)

    def test_oracle_curve(self):
        rng = np.random.default_rng(17)
        for _ in range(10):
            y = rng.integers(-1, 2, 30)
            for k in range(len(y) + 1):
                self.assertAlmostEqual(
                    top(y, k) @ y, min(k, sum(y > 0)) - max(0, k - len(y) + sum(y < 0))
                )
                self.assertAlmostEqual(top(y, k, True) @ y, min(k, sum(y > 0)))


class ReplayTests(unittest.TestCase):
    def test_timing_and_settlement(self):
        x = np.zeros((1, 2, 58))
        x[0, 0, -1] = 25
        events = np.full((1, 2, 3, 240), 128, dtype=np.uint8)
        events[..., -1] |= 64
        events[0, 0, 2, 20:25] |= 23
        spans = np.zeros((1, 2, 3, 3))
        y = settled(events, x, spans)
        self.assertEqual(y.sum(), 1)
        self.assertEqual(y[0, 0, 0, 2], 1)
        np.testing.assert_equal(context(x)[0, 0, :, 58], [20, 40, 235])
        self.assertFalse(context(x)[0, 1].any())
        events[0, 0, 2, 20] = 128
        self.assertEqual(settled(events, x, spans).sum(), 0)

    def test_constant_features_and_inactive_starts(self):
        x = np.zeros((4, 9, 3))
        y = np.zeros_like(x)
        live = np.ones((4, 9), bool)
        live[:, 0] = False
        y[live, 2] = 1
        model = fit_ridge_flip(x[live], y[live])
        np.testing.assert_allclose(
            predict_flip(model, x[0]), np.tile([0, 0, 1], (9, 1))
        )
        cal = calibrate_kairos_group(x, y, live)
        a = apply_kairos_group(cal, x, live)
        np.testing.assert_equal(a, live * 2)

    def test_shared_depth_and_components(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            root = Path(folder)
            (root / "geometry").mkdir()
            rng = np.random.default_rng(42)
            x = rng.normal(size=(100, 8))
            xyz = rng.uniform(0.5, 1.2, (100, 3))
            m = np.c_[x, xyz, xyz[:, :2] / xyz[:, 2:]]
            groups = np.arange(100) // 2
            p = root / "geometry/panel.npz"

            def save(folds):
                np.savez(
                    p,
                    data=m,
                    conditioned=np.arange(100) % 2,
                    components=groups,
                    folds=folds,
                )

            save(groups % 5)
            geometry.run(root, root)
            intervals.intervals(root, root)
            with np.load(root / "predictions.npz") as d:
                np.testing.assert_equal(d["pred"][:, 2], d["pred"][:, 5])
            self.assertEqual(
                json.loads((root / "intervals.json").read_text())["clusters"], 50
            )
            save(np.arange(100) % 5)
            with self.assertRaises(AssertionError):
                geometry.run(root, root)

    def test_demo(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            root = Path(folder)
            report = demo.run(root)
            self.assertTrue(report["synthetic"])
            self.assertEqual(report, demo.run(root))
            self.assertEqual(report, json.loads((root / "metrics.json").read_text()))
