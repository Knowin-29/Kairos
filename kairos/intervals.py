"""Paired stratified component resampling for frozen out-of-fold assignments."""

import json

import numpy as np

from .budget import top


def intervals(root, out):
    with np.load(root / "geometry/panel.npz", allow_pickle=False) as archive:
        data = {name: archive[name] for name in archive.files if name != "row_ids"}
    with np.load(out / "predictions.npz", allow_pickle=False) as archive:
        result = {name: archive[name] for name in archive.files if name != "row_ids"}
    y = result["y"]
    a, b = np.split(result["pred"], 2, 1)
    scores = result["scores"]
    assert np.array_equal(y, data["data"][:, 8:11])

    def passed(z):
        return (np.linalg.norm(z - y, axis=1) <= 0.1 * y[:, 2]).astype(int)

    delta = passed(b) - passed(a)
    groups = data["components"]
    fold = data["folds"]
    full = []
    for f in range(5):
        idx = fold == f
        n = idx.sum()
        k = n // 10
        policies = []
        for method in (0, 1):
            decision = top(scores[idx, method], k)
            policies.append(decision * delta[idx])
        u, v = policies
        _, inverse = np.unique(groups[idx], return_inverse=True)
        z = np.stack(
            [
                np.bincount(inverse, weights=t)
                for t in [np.ones(n), delta[idx], u, v, u - v]
            ],
            axis=1,
        )
        full.append(z)
        print(f, n, u.sum(), v.sum(), (u - v).sum())
    assert sum(map(len, full)) == len(set(groups))
    allrows = np.concatenate(full).sum(0)
    assert allrows[0] == len(y)
    rng = np.random.default_rng(20122026)
    draws = []
    for chunk in range(50):
        q = sum(
            group[rng.integers(len(group), size=(100, len(group)))].sum(1)
            for group in full
        )
        draws.append(q[:, 1:] / q[:, :1] * 100)
    a = np.concatenate(draws)
    res = dict(
        unit="percentage points over full sample",
        n=len(y),
        clusters=len(set(groups)),
        draws=len(a),
        seed=20122026,
        conditioning="frozen OOF predictions and assignments, within fold",
    )
    for i, k in enumerate(
        ["ray_xyz", "signed_xyz", "difficulty_xyz", "signed_difficulty"]
    ):
        res[k] = dict(
            pp=allrows[i + 1] / len(y) * 100,
            ci=np.quantile(a[:, i], [0.025, 0.975]).tolist(),
            by_fold=[float(g[:, i + 1].sum()) for g in full],
        )
    (out / "intervals.json").write_text(json.dumps(res, indent=2))
    print(res["signed_difficulty"])
