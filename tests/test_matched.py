import unittest
from itertools import permutations, product
from collections import Counter
import numpy as np
from kairos.handoff.exact import law
from kairos.handoff.decisions import rules, readout
from kairos.handoff.matched import lift, lookup, apply_lookup, FIXED
from kairos.handoff.heads import view


class MatchedTest(unittest.TestCase):
    def test_action_replacement(self):
        commands = np.arange(-1, 15)
        result = lift(commands)
        self.assertEqual(result[0], -1)
        np.testing.assert_array_equal(result // 3, commands // 3)
        np.testing.assert_array_equal(result[1:] % 3, np.ones(15))
        np.testing.assert_array_equal(lift(result), result)

    def test_exact_delay_assignment(self):
        rng = np.random.default_rng(501)
        for n in [3, 4, 5, 6, 7]:
            tag = rng.integers(0, 3, n)
            outcome = rng.integers(0, 2, (n, 3))
            possible = rng.random((n, 3)) > 0.25
            possible[np.arange(n), tag] = True
            brute = Counter(
                int(outcome[np.arange(n), p].sum())
                for p in set(permutations(tag))
                if possible[np.arange(n), p].all()
            )
            self.assertEqual(law(outcome, possible, tag), brute)

    def test_transfer_targets(self):
        d = dict(
            mask=np.ones((1, 5), bool),
            full=np.ones((1, 3, 2)),
            y=np.zeros((1, 5, 3, 3, 2)),
        )
        d["y"][:, :, 1, 2, 0] = 1
        for kind in ("terminal", "learned_loss"):
            self.assertEqual(view(d, kind)[1].sum(), 0)
            self.assertEqual(view(d, kind, motion=1)[1].sum(), 5)
        d["full"][:] = 0
        self.assertEqual(view(d, "learned_loss")[1].sum(), 5)

    def test_task_delay_vs_enumeration(self):
        # A single allowed loss shared across three tasks. Some late exits are infeasible.
        n = 54
        d = dict(
            id=np.column_stack(
                [np.repeat([0, 1, 2], 18), np.tile(np.arange(18), 3), np.full(n, 10)]
            ),
            clock=np.tile([120, 130, 140, 160, 200], (n, 1)),
            y=np.ones((n, 5, 3, 3, 2)),
            full=np.ones((n, 3, 2)),
            fixed=np.zeros((n, 3, 3, 2)),
        )
        d["clock"][35, 4] = 260
        d["mask"] = d["clock"] < 260
        d["y"][0, 0, 1] = 0
        d["y"][18, :2, 1] = 0
        d["y"][36:39, :4, 1] = 0
        obs = {k: d[k] for k in ("id", "mask")}
        tab = lookup(d)
        choice = apply_lookup(obs, tab)

        def key(code):
            x = readout(d, code)
            return (int(x["calls"].sum()), int(x["loss"].sum()), -int(x["hit"].sum()))

        ref = rules(obs)
        results = [
            key(
                np.concatenate(
                    [ref[a][j * 18 : (j + 1) * 18] for j, a in enumerate(choices)]
                )
            )
            for choices in product(FIXED, repeat=3)
        ]
        self.assertEqual(key(choice), min(z for z in results if z[1] <= 1))
        self.assertEqual(tab, {"0": "rise1", "1": "rise0", "2": "rise8"})
