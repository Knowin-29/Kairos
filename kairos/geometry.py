"""Matched, non-visual coordinate probe. The calibration and test folds never fit the predictors."""

import json

import numpy as np

from .budget import top


def run(root, out):
    with np.load(root / "geometry/panel.npz", allow_pickle=False) as archive:
        data = {name: archive[name] for name in archive.files if name != "row_ids"}
    M = data["data"]
    fold = data["folds"]
    known = data["conditioned"].astype(bool)
    assert (
        M.shape == (len(fold), 13) and np.all(np.isfinite(M)) and np.all(M[:, 10] > 0)
    )
    assert set(fold) == set(range(5)) and known.any() and (~known).any()
    groups = [set(data["components"][fold == f]) for f in range(5)]
    assert sum(map(len, groups)) == len(set(data["components"]))
    X = M[:, :8].copy()
    X[~known, 4:8] = 0
    X = np.c_[X, known.astype(float)]
    xyz = M[:, 8:11]
    ray = M[:, 11:]
    assert np.allclose(xyz[:, :2] / xyz[:, 2:], ray, atol=5.01e-7, rtol=0)
    pred = np.zeros((len(M), 6))
    scores = np.zeros((len(M), 2))
    params = {}

    def regress(x, tr, y, key):
        # Standardize the linear and quadratic terms using fit rows only.
        i, j = np.triu_indices(x.shape[1])
        a = np.c_[x, x[:, i] * x[:, j]]
        m = a[tr].mean(0)
        std = np.maximum(a[tr].std(0), 1e-6)
        a = np.c_[np.ones(len(x)), np.clip((a - m) / std, -5, 5)]
        reg = np.eye(a.shape[1]) * 20
        reg[0, 0] = 0
        w = np.linalg.solve(a[tr].T @ a[tr] + reg, a[tr].T @ y[tr])
        params[key + "_m"] = m
        params[key + "_sd"] = std
        params[key + "_w"] = w
        return a @ w

    def err(p):
        return np.linalg.norm(p - xyz, axis=1) / xyz[:, 2]

    for f in range(5):
        te = fold == f
        cal = fold == (f + 1) % 5
        tr = ~(te | cal)
        both = regress(X, tr, np.c_[xyz, ray], f"geometry{f}")
        a = both[:, :3]
        b = a.copy()
        b[:, :2] = both[:, 3:] * a[:, 2:]
        # The two decoders have byte-identical predicted depth.
        e1 = err(a)
        e2 = err(b)
        g = (e2 <= 0.1) * 1.0 - (e1 <= 0.1) * 1.0
        u = regress(X, cal, np.c_[g, e1 > 0.1], f"selector{f}")
        scores[te] = u[te]
        pred[te] = np.c_[a, b][te]
    a, b = pred[:, :3], pred[:, 3:]
    e1, e2 = err(a), err(b)
    gain = (e2 <= 0.1) * 1.0 - (e1 <= 0.1) * 1.0

    def stats(m):
        return dict(
            n=int(m.sum()),
            xyz=int(sum(e1[m] <= 0.1)),
            ray=int(sum(e2[m] <= 0.1)),
            rescues=int(sum(gain[m] > 0)),
            harms=int(sum(gain[m] < 0)),
            median_xyz=float(np.median(e1[m])),
            median_ray=float(np.median(e2[m])),
        )

    metrics = {
        k: stats(v)
        for k, v in [("all", fold >= 0), ("with_K", known), ("without_K", ~known)]
        + [(f"fold{f}", fold == f) for f in range(5)]
    }
    routes = []
    for pct in (5, 10, 20, 50):
        agg = dict(
            pct=pct,
            k=0,
            used=0,
            quota=0.0,
            cap=0.0,
            difficulty=0.0,
            random=0.0,
            oracle=0.0,
        )
        for f in range(5):
            z = gain[fold == f]
            val = scores[fold == f]
            k = int(len(z) * pct / 100)
            m = min(k, int(sum(val[:, 0] > 0)))

            def net(s, k):
                return float(top(s, k) @ z)

            agg["k"] += k
            agg["used"] += m
            agg["quota"] += net(val[:, 0], k)
            agg["cap"] += net(val[:, 0], m)
            agg["difficulty"] += net(val[:, 1], k)
            agg["random"] += float(z.mean() * k)
            agg["oracle"] += net(z, k)
        routes.append(agg)
    metrics["routes"] = routes
    assert np.array_equal(a[:, 2], b[:, 2]) and np.isfinite(pred).all()
    np.savez_compressed(
        out / "predictions.npz", pred=pred, scores=scores, folds=fold, y=xyz
    )
    np.savez_compressed(out / "models.npz", **params)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False))
    print(metrics["all"], routes[0])
