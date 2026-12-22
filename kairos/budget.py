"""Expected assignment weights under uniform tie breaking."""

import numpy as np


def top(scores, k, positive=False):
    x = np.asarray(scores, dtype=float)
    if (
        x.ndim != 1
        or not np.isfinite(x).all()
        or isinstance(k, (bool, np.bool_))
        or not isinstance(k, (int, np.integer))
        or not 0 <= k <= len(x)
    ):
        raise ValueError("Expected finite 1D scores and an integer quota in [0, n]")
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
    outcomes = np.asarray(outcomes, dtype=float)
    if outcomes.shape != weights.shape or not np.isfinite(outcomes).all():
        raise ValueError("Expected one finite outcome for each score")
    certain = weights == 1
    partial = (weights > 0) & ~certain
    value = outcomes[certain].sum()
    if partial.any():
        value += (k - certain.sum()) * outcomes[partial].mean()
    return float(value)


def envelope(n, rescues, harms, k):
    """Best paired net gains for exactly k and at most k requests, respectively."""
    counts = (n, rescues, harms, k)
    if any(
        isinstance(a, (bool, np.bool_)) or not isinstance(a, (int, np.integer)) or a < 0
        for a in counts
    ):
        raise ValueError("Counts must be nonnegative integers")
    n, rescues, harms, k = map(int, counts)
    if rescues + harms > n or k > n:
        raise ValueError("Inconsistent counts or request count")
    best_cap = min(k, rescues)
    return best_cap - max(0, k - (n - harms)), best_cap


def audit(default, alternative, scores, k):
    """Compare two allocation rules on aligned outcomes with a common ranking.

    Supply binary outcomes and one pre-decision score per eligible case.
    Fractional counts are expectations over ties at the cutoff.
    """
    a, b, x = map(np.asarray, (default, alternative, scores))
    if not (
        a.ndim == 1
        and a.shape == b.shape == x.shape
        and np.isin(a, [0, 1]).all()
        and np.isin(b, [0, 1]).all()
    ):
        raise ValueError("Expected aligned 1D scores and binary outcome arrays")
    z = b.astype(float) - a.astype(float)
    r, h = int(sum(z > 0)), int(sum(z < 0))
    fixed, cap = envelope(len(z), r, h, k)

    def measure(positive):
        weights = top(x, k, positive=positive)
        m = round(float(weights.sum()))
        bound, available = envelope(len(z), r, h, m)
        net = float(weights @ z)
        return dict(
            used=m,
            rescues=float(weights[z > 0].sum()),
            harms=float(weights[z < 0].sum()),
            net=net,
            missed_capacity=cap - available,
            forced_harms=available - bound,
            ranking_loss=bound - net,
        )

    return dict(
        n=len(z),
        rescues=r,
        harms=h,
        k=int(k),
        best_quota=fixed,
        best_cap=cap,
        quota=measure(False),
        cap=measure(True),
    )
