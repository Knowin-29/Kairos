"""Decode paired replay logs without reading simulator state after the decision."""

import numpy as np

DEADLINES = (20, 40, 260)


def settled(events, features, spans):
    """Read five ticks ending at the deadline. Output axes are task, start, window, action."""
    shape = features.shape[:2]
    assert features.shape == (*shape, 58) and events.shape == (*shape, 3, 240)
    assert (
        spans.shape == (*shape, 3, 3)
        and np.isfinite(spans).all()
        and np.all(spans >= 0)
    )
    assert events.dtype == np.uint8 and np.all(events & 128)
    assert np.array_equal(spans[:, :, -1] <= 0.002, (events[..., -1] & 64) != 0)
    tick = features[..., 57]
    assert np.all((tick == 0) | ((tick >= 25) & (tick <= 245) & (tick % 5 == 0)))
    # The trace begins at tick 21. Inactive starts use the terminal observation.
    end = np.minimum(tick[..., None] + np.array(DEADLINES), 260)
    at = np.where(tick[..., None] > 0, end, 260).astype(int) - 21
    indices = at[..., None, None] + np.arange(-4, 1)
    windows = np.take_along_axis(events[:, :, None, :, :], indices, axis=4)
    stable = np.all((windows & 15) == 7, axis=-1)
    released = (windows[..., -1] & 16) != 0
    y = (stable & released & (spans <= 0.002)).astype(float)
    assert np.all(y[tick == 0] == y[tick == 0, :1, :1])
    return y


def context(x):
    """Augment the decision state with the available horizon and its logarithm."""
    tick = x[..., 57]
    remaining = np.minimum(260 - tick[..., None], DEADLINES)
    state = np.broadcast_to(x[:, :, None, :], (*x.shape[:2], 3, 58))
    z = np.concatenate(
        [state, remaining[..., None], np.log1p(remaining[..., None])], axis=-1
    )
    z[tick == 0] = 0
    return z


def surface(x, g, moment):
    """Convert path coefficients to eight surface statistics for the room split."""
    assert g.shape == (*x.shape[:2], 21) and np.all(g[x[..., 57] == 0] == 0)
    paths = g[..., 6:].reshape(*g.shape[:2], 3, 5)
    squared = paths[..., 1] + np.sum(paths[..., 2:] * moment, axis=-1)
    center = np.sqrt(paths[..., 0].max(-1))
    extent = np.sqrt(squared.max(-1))
    mm = 1000 * np.stack(
        [g[..., 0], g[..., 1], center, extent, g[..., 2], g[..., 3]], axis=-1
    )
    features = np.concatenate([np.copysign(np.log1p(abs(mm)), mm), g[..., 4:6]], -1)
    return np.repeat(features[:, :, None, :], 3, axis=2)
