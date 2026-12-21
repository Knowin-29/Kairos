"""Development diagnostics, grouped by held-out scene. No new VLM inference."""

import json

import numpy as np

from .budget import top


def run(root, out, reference):
    panel = json.loads((root / "s4/per-answer.json").read_text())
    feat = json.loads((root / "s4/features.json").read_text())
    ids = sorted(feat)
    models = {r["model"] for r in panel}
    assert (
        reference in models
        and len(ids) >= 20
        and len(panel) == len(ids) * 2 * len(models)
    )
    summary = {}
    diagnostic = {}
    for model in sorted({z["model"] for z in panel}):
        pairs = {}
        for cond in ["no_k", "with_k"]:
            block = {
                z["pair_id"]: z
                for z in panel
                if z["model"] == model and z["condition"] == cond
            }
            assert sorted(block) == ids
            A, B, C = np.array(
                [
                    [block[i][c + "_passed"] for i in ids]
                    for c in ["baseline", "oracle_ray", "oracle_z"]
                ],
                int,
            )
            pairs[cond] = A
            assert np.isin([A, B, C], [0, 1]).all()
            diagnostic[model + "_" + cond] = dict(
                n=len(A),
                base=int(A.sum()),
                ray=int(B.sum()),
                depth=int(C.sum()),
                ray_lost=int((B < A).sum()),
                depth_lost=int((C < A).sum()),
            )
        a, b = pairs.values()
        summary[model] = dict(
            base=int(a.sum()),
            with_k=int(b.sum()),
            fixed=int((b > a).sum()),
            broken=int((b < a).sum()),
        )
        if model == reference:
            old, new = a, b

    def features(z):
        x, y, r, b = np.array(z["box"]) / 1000
        p, q, d = z["point"]
        return [
            (x + r) / 2,
            (y + b) / 2,
            r - x,
            b - y,
            (r - x) * (b - y),
            p,
            q,
            d,
            float(d <= 0),
        ]

    X = np.array([features(feat[i]) for i in ids])
    estimators = {}
    rows = []
    folds = np.arange(len(ids)) % 5
    for fold in range(5):
        tr = folds != fold
        te = ~tr
        mu = X[tr].mean(0)
        sd = np.maximum(1e-6, X[tr].std(0))
        S = np.c_[np.ones(len(ids)), np.clip((X - mu) / sd, -5, 5)]
        R = np.eye(S.shape[1]) * 20
        R[0, 0] = 0
        w = np.linalg.solve(
            S[tr].T @ S[tr] + R, S[tr].T @ np.stack([new - old, 1 - old], 1)[tr]
        )
        estimates = S[te] @ w
        for j, k in enumerate(np.where(te)[0]):
            rows.append(
                dict(
                    i=int(k),
                    fold=fold,
                    signed=float(estimates[j, 0]),
                    difficulty=float(estimates[j, 1]),
                    a=int(old[k]),
                    b=int(new[k]),
                )
            )
        estimators[str(fold)] = dict(mean=mu.tolist(), sd=sd.tolist(), w=w.tolist())
    policy = {}
    for cap in [1, 2, 4]:
        policy[cap] = {}
        for method in ["signed", "difficulty", "random", "oracle"]:
            gain = 0
            for f in range(5):
                group = [z for z in rows if z["fold"] == f]
                z = np.array([i["b"] - i["a"] for i in group])
                if method == "random":
                    gain += float(z.mean() * cap)
                    continue
                rank = z if method == "oracle" else np.array([i[method] for i in group])
                gain += float(top(rank, cap) @ z)
            policy[cap][method] = gain
    for k, o in [
        ("metrics", dict(diagnostic=diagnostic, paired=summary, net_changes=policy)),
        ("predictions", rows),
        ("models", estimators),
    ]:
        (out / (k + ".json")).write_text(json.dumps(o, indent=2, allow_nan=False))
    print(summary, policy)
