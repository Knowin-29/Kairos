"""Observable prefix descriptors. States contain XYZ, the observed robot0_eef_quat, and finger joints."""

import numpy as np


def desc(s, u, n, epoch, h):
    # Trajectory prefix through n commands, not the first observation of the next query.
    s = s[: n + 1]
    u = u[:n]
    a = u[-h:]
    g = u[:, 6] < 0
    kin = np.r_[
        n / 240,
        h / 10,
        epoch / 8,
        g[-1],
        g[-h:].mean(),
        g[-10:].mean(),
        g.mean(),
        np.count_nonzero(g[1:] != g[:-1]) / 10,
        (~g).sum() / 240,
        np.argmax(~g[::-1]) / 10,
        s[-1, 7:] * 10,
        np.diff(s[-2:, 7:], axis=0).ravel() * 50,
    ]
    spatial = np.r_[s[-1, :7], s[-1, :3] - s[0, :3]]
    path = []
    for width in (1, 3, 5, 10, 20):
        lo = max(0, n - width)
        d = s[-1, :3] - s[lo, :3]
        p = np.diff(s[lo:, :3], axis=0)
        path.extend(
            [
                *d * 10,
                np.linalg.norm(d) * 10,
                np.linalg.norm(p, axis=1).sum() * 10,
                np.ptp(s[lo:, 2]) * 10,
                np.linalg.norm(s[-1, 3:7] - s[lo, 3:7]),
                *u[lo:, :3].mean(0),
                np.linalg.norm(u[lo:, :3], axis=1).mean(),
            ]
        )
    return np.r_[kin, spatial, path, a[-1, :6], a[:, :6].mean(0)].astype("f")
