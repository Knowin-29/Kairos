"""Evaluate question-only screening by held-out source family."""

import json

import numpy as np

from .budget import top


def run(root, out):
    d = json.loads((root / "blind/panel.json").read_text())
    assert len(set(i[0] for i in d)) == len(d) and len({i[1] for i in d}) > 1

    def prompt(q):
        t = q.lower().split()
        return [
            len(t),
            len(q),
            float(any(c.isdigit() for c in q)),
            *[
                float(t[0] == s)
                for s in (
                    "what",
                    "where",
                    "how",
                    "which",
                    "is",
                    "are",
                    "does",
                    "who",
                    "why",
                )
            ],
            float("how many" in q.lower()),
            float("color" in q.lower()),
        ]

    X = np.array([prompt(i[2]) for i in d])
    y = np.array([int(not i[3]) for i in d])
    src = np.array([i[1] for i in d])
    groups = np.array(["vqa2" if s.startswith("vqa2_") else s for s in src])
    assert len(set(groups)) >= 2
    res = {}
    pred = []
    models = {}
    for g in sorted(set(groups)):
        tr = groups != g
        te = ~tr
        m = X[tr].mean(0)
        sd = np.maximum(1e-6, X[tr].std(0))
        A = np.c_[np.ones(len(X)), np.clip((X - m) / sd, -5, 5)]
        R = np.eye(A.shape[1]) * 20
        R[0, 0] = 0
        w = np.linalg.solve(A[tr].T @ A[tr] + R, A[tr].T @ y[tr])
        s = A[te] @ w
        models[g] = dict(mu=m.tolist(), sd=sd.tolist(), w=w.tolist())
        for j, i in enumerate(np.where(te)[0]):
            pred.append(
                dict(
                    i=int(i), group=g, source=src[i], risk=float(s[j]), failed=int(y[i])
                )
            )
        k = int(np.ceil(0.1 * len(s)))
        tp = float(top(s, k) @ y[te])
        res[g] = dict(
            n=len(s),
            failures=int(y[te].sum()),
            reviews=k,
            caught=tp,
            random=k * float(y[te].mean()),
        )
    strata = {
        s: dict(n=int((src == s).sum()), passed=int((1 - y[src == s]).sum()))
        for s in sorted(set(src))
    }
    for k, o in [
        ("metrics", dict(groups=res, strata=strata)),
        ("predictions", pred),
        ("models", models),
    ]:
        (out / (k + ".json")).write_text(json.dumps(o, indent=2, allow_nan=False))
    print(res)
