"""Exact uniform reallocation of time and motion within a task at fixed policy calls.

This is a retrospective comparator. A task holds a multiset of observed (delay, motion)
pairs. Starting at each possible release, a pair fits when its decision precedes the
horizon. The recursion counts valid assignments, each weighted once.
"""

from functools import lru_cache
from collections import Counter
from fractions import Fraction
import numpy as np


def law(outcome, allowed, assignment):
    assignment = tuple(map(int, assignment))
    options = tuple(sorted(set(assignment)))
    start = tuple(assignment.count(k) for k in options)
    n = len(assignment)
    assert n == len(outcome) == len(allowed)
    assert all(allowed[j, a] for j, a in enumerate(assignment))

    @lru_cache(None)
    def recur(left):
        j = n - sum(left)
        if j == n:
            return ((0, 1),)
        hist = Counter()
        for idx, k in enumerate(options):
            if left[idx] == 0 or not allowed[j, k]:
                continue
            remain = list(left)
            remain[idx] -= 1
            for v, f in recur(tuple(remain)):
                hist[int(outcome[j, k]) + v] += f
        return tuple(sorted(hist.items()))

    counts = dict(recur(start))
    assert counts
    return counts


def complete_law(y, mask, action, tasks):
    """Counts, support, quantiles and tail area. Products and convolutions stay integral."""
    fold = []
    hist = {0: 1}
    for t in np.unique(tasks):
        pick = tasks == t
        d = law(y[pick], mask[pick], action[pick])
        fold.append(float(Fraction(sum(s * n for s, n in d.items()), sum(d.values()))))
        score = Counter()
        for k, x in hist.items():
            for b, v in d.items():
                score[k + b] += x * v
        hist = score
    total = sum(hist.values())
    realized = int(y[np.arange(len(action)), action].sum())
    expected = float(Fraction(sum(k * v for k, v in hist.items()), total))

    def quantile(p):
        m = 0
        for k, v in sorted(hist.items()):
            m += v
            if m * 1000 >= p * total:
                return int(k)

    assert realized in hist and abs(sum(fold) - expected) < 1.0e-10
    return dict(
        total=str(total),
        actual=realized,
        mean=expected,
        interval=[quantile(25), quantile(975)],
        support=[min(hist), max(hist)],
        probability_at_least_observed=float(
            Fraction(sum(v for k, v in hist.items() if k >= realized), total)
        ),
        task_mean=fold,
        pmf={str(k): float(Fraction(v, total)) for k, v in sorted(hist.items())},
    )
