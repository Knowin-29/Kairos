"""Expected assignment weights under uniform tie breaking."""

import numpy as np


def top(scores, k, positive=False):
    x = np.asarray(scores, dtype=float)
    if (
        x.ndim != 1
        or not np.isfinite(x).all()
        or not isinstance(k, (int, np.integer))
        or not 0 <= k <= len(x)
    ):
        raise ValueError("Expected finite 1D scores and an integer budget in [0, n]")
    if positive:
        k = min(k, int(np.count_nonzero(x > 0)))
    if not k:
        return np.zeros_like(x)
    threshold = np.partition(x, len(x) - k)[-k]
    above = x > threshold
    ties = x == threshold
    return above.astype(float) + ties * ((k - int(above.sum())) / int(ties.sum()))


def expected_gain(scores, k, outcomes):
    """Compute the exact quota expectation, summing the tied block as one group."""
    weights = top(scores, k)
    certain = weights == 1
    partial = (weights > 0) & ~certain
    value = outcomes[certain].sum()
    if partial.any():
        value += (k - certain.sum()) * outcomes[partial].mean()
    return float(value)
