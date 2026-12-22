"""Threshold values for an exact quota and an upper limit on interventions."""

import numpy as np

from .budget import audit, envelope, top

__all__ = ["audit", "envelope", "threshold_value", "top"]


def threshold_value(scores, k, *, cap=False):
    """Return a minimizing price, an optimal assignment and its value.

    Ties share the remaining slots in expectation. Under a cap, even a
    zero score gets no slot. The exact quota can have a negative price.
    """
    x = np.asarray(scores, dtype=float)
    w = top(x, k, positive=cap)
    t = float(np.partition(x, len(x) - k)[-k]) if k else float(max(x, default=0))
    if cap:
        t = max(t, 0.0)
    dual = float(k * t + np.maximum(x - t, 0).sum())
    return dict(threshold=t, weights=w, value=float(w @ x), dual=dual)
