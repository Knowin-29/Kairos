"""Causal actions for a policy that predicts ten 7-dimensional commands per call."""

from __future__ import annotations

import math

import numpy as np


def forecast(current, previous=None):
    """Blend the five overlapping positions in chronological order, including gripper amplitude."""
    assert current.shape == (10, 7)
    if previous is None:
        return current[:5].copy()
    assert previous.shape == current.shape
    decay = math.exp(-0.01)
    return ((previous[5:].astype(float) + decay * current[:5]) / (1 + decay)).astype(np.float32)


def opening(history, block):
    """Return the first index within this block that commands a release after a closed prefix."""
    assert block.shape in ((5, 7), (10, 7))
    if len(history) < 5 or np.any(history[-5:, 6] < 0):
        return None
    pos = np.flatnonzero(block[:, 6] < 0)
    return int(pos[0]) if len(pos) else None


def terminal(n, *, mode="open", last_grip=None):
    """Commands for n remaining control steps. The first row has offset zero."""
    assert mode in ("open", "rise", "hold") and n >= 0
    if mode == "hold" and last_grip is None:
        raise ValueError("Holding requires a gripper command")
    a = np.zeros((n, 7), np.float32)
    a[:, 6] = last_grip if mode == "hold" else -1.0
    if mode == "rise":
        a[2:12, 2] = 0.2
    return a


def block_ends(history, block, horizon=240):
    """Create the three executable continuations after paying for one common prediction.

    The caller supplies the h actions that would execute from this forecast. A None
    result tells the caller to execute the block and continue querying the policy.
    """
    j = opening(history, block)
    n = horizon - len(history)
    if j is None or n <= len(block):
        return None
    return {
        name: np.concatenate([block[:k], terminal(n - k)])
        for name, k in [("cut", j), ("one", j + 1), ("end", len(block))]
    }


def settle(p):
    """Three physical readings. See the column order in docs/placement.md."""
    assert p.shape == (240, 10) and np.isfinite(p).all()
    assert np.array_equal(p[:, 0], np.arange(21, 261)) and np.all(np.diff(p[:, 8:], axis=0) >= 0)
    readings = []
    for end in (160, 200, 240):
        sl = p[end - 5 : end]
        contact = bool(np.all(sl[:, 1:4] == 1) and not np.any(sl[:, 4]))
        stable = np.linalg.norm(sl[:, None, 5:8] - sl[None, :, 5:8], axis=2).max() <= 0.002
        protected = sl[-1, 8] <= 0.01 and sl[-1, 9] <= 0.03
        readings.append([int(contact and stable and protected), int(sl[-1, 1])])
    return np.asarray(readings, dtype=np.int8)
