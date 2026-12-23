import unittest
from pathlib import Path

import numpy as np
from kairos.handoff.control import block_ends, forecast, opening, settle, terminal
from kairos.handoff.verify import check_release


class ReleaseTest(unittest.TestCase):
    def test_arms(self):
        hist = np.ones((10, 7), np.float32)
        pred = hist.copy()
        pred[4:, 6] = -1
        self.assertEqual(opening(hist, pred), 4)
        paths = block_ends(hist, pred)
        self.assertEqual([np.count_nonzero(p[:, 0]) for p in paths.values()], [4, 5, 10])
        self.assertTrue(all(len(p) == 230 for p in paths.values()))
        self.assertIsNone(block_ends(hist, pred, 20))
        hist[-1, 6] = -1
        self.assertIsNone(block_ends(hist, pred))

    def test_motion(self):
        self.assertEqual(
            np.flatnonzero(terminal(16, mode="rise")[:, 2]).tolist(), list(range(2, 12))
        )
        self.assertTrue(np.all(terminal(7, mode="hold", last_grip=0.3)[:, 6] == np.float32(0.3)))

    def test_blend(self):
        x = np.ones((10, 7), "f")
        self.assertTrue(np.array_equal(forecast(x), x[:5]))
        np.testing.assert_allclose(
            forecast(x, 2 * x), (2 + np.exp(-0.01)) / (1 + np.exp(-0.01)), atol=1.0e-6
        )

    def test_motion_threshold(self):
        logs = np.zeros((240, 10))
        logs[:, 0] = np.arange(21, 261)
        logs[:, 1:4] = 1
        self.assertTrue(settle(logs).all())
        logs[-1, 5] = 0.002
        self.assertEqual(settle(logs)[2, 0], 1)
        logs[-1, 5] += 0.00001
        self.assertEqual(settle(logs)[2].tolist(), [0, 1])
        logs[-1, 5] = 0
        logs[-3, 4] = 1
        self.assertEqual(settle(logs)[2, 0], 0)
        logs[-3, 4] = 0
        logs[-4:, 8] = 0.01001
        self.assertEqual(settle(logs)[:, 0].tolist(), [1, 1, 0])

    def test_aggregate_consistency(self):
        out = check_release(Path(__file__).resolve().parents[1] / "docs/data/placements.json")
        self.assertEqual(set(out), {"h5", "h10"})
