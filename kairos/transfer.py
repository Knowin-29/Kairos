"""Budget-matched ranking comparison. All scores use the same prefix per dataset."""

import json

import numpy as np

from .budget import expected_gain, top
from .core import build_features, fit_ridge_flip, load_all_data, predict_flip


def run(root, out, tag):
    d = load_all_data(root / "events")
    results = {}
    arrays = {}
    for room in (True, False):
        name = "room" if room else "bowl"
        x = d["x_room" if room else "x_te"]
        xt = d["x_tr"]
        y = d["s_room" if room else "y_te"]
        yt = d["y_tr"]
        N = x[..., 57] > 0
        M = xt[..., 57] > 0
        if room:
            X, T = (
                build_features(z, d["g_" + k], d["moment"])[0]
                for z, k in [(xt, "tr"), (x, "room")]
            )
        else:
            X, T = build_features(xt)[0], build_features(x)[0]
        folds = (
            [(np.arange(10), np.arange(17))]
            if room
            else [(np.arange(1 - k, 10, 2), np.arange(k, 10, 2)) for k in (0, 1)]
        )
        rows = []
        for fold, (tr, te) in enumerate(folds):
            for t in range(3):
                a = X[tr, :, t][M[tr]]
                b = T[te, :, t][N[te]]
                u = yt[tr, :, t][M[tr]]
                v = y[te, :, t][N[te]]
                n = len(v)
                model = fit_ridge_flip(a, u, reg=48 if room else 120)
                delta = predict_flip(model, b)[:, 2]

                # Same standardization, intercept, regularizer and target family for all ranks.
                def ridge(z):
                    return predict_flip(
                        fit_ridge_flip(
                            a,
                            np.stack([np.zeros(len(z)), z, z], 1),
                            reg=48 if room else 120,
                        ),
                        b,
                    )[:, 1]

                failure = ridge(1 - u[:, 0])
                blind = ridge(u[:, 1] - u[:, 0])
                info = ridge(u[:, 2] - u[:, 1])
                key = f"{name}_{fold}_{t}"
                z = v[:, 2] - v[:, 0]
                scores = dict(
                    signed=delta,
                    difficulty=failure,
                    uncertainty=-abs(failure - 0.5),
                    info=info,
                    delay=blind,
                    oracle=z,
                )
                arrays[key + "_targets"] = v
                for k, m in scores.items():
                    arrays[key + "_" + k] = m
                for pct in (5, 10, 20, 50):
                    cap = int(np.floor(n * pct / 100))
                    row = dict(
                        fold=fold,
                        t=t,
                        pct=pct,
                        n=n,
                        cap=cap,
                        random=cap * float(z.mean()),
                    )
                    for k, m in scores.items():
                        # Uniform tie breaking in expectation at the cutoff.
                        row[k] = expected_gain(m, cap, z)
                    rows.append(row)
        results[name] = dict(cells=rows, by_budget={})
        for pct in (5, 10, 20, 50):
            sub = [r for r in rows if r["pct"] == pct]
            results[name]["by_budget"][pct] = {
                k: sum(r[k] for r in sub) for k in ("cap", "random", *scores)
            }
    if tag == "caps":
        # Conditional analysis of the upper-budget version on the same fixed folds.
        # Ties at the threshold are fractional evaluations under uniform tie breaking.
        report = {}
        for dataset in ("room", "bowl"):
            cells = []
            for row in results[dataset]["cells"]:
                stem = f"{dataset}_{row['fold']}_{row['t']}"
                outcomes = arrays[stem + "_targets"]
                truth = outcomes[:, 2] - outcomes[:, 0]
                score = arrays[stem + "_signed"]
                n = len(truth)
                r = int(sum(truth > 0))
                h = int(sum(truth < 0))
                k = row["cap"]
                active = top(score, k, positive=True)
                m = int(round(active.sum()))
                curve = np.minimum(np.arange(n + 1), r) - np.maximum(
                    0, np.arange(n + 1) - n + h
                )
                np.testing.assert_array_equal(
                    curve, np.r_[0, np.cumsum(np.sort(truth)[::-1])]
                )
                assert row["oracle"] == curve[k]
                cells.append(
                    dict(
                        fold=row["fold"],
                        t=row["t"],
                        pct=row["pct"],
                        cap=k,
                        used=m,
                        net=float(active @ truth),
                        positive=r,
                        negative=h,
                        neutral=n - r - h,
                        bound_fixed=float(curve[k]),
                        bound_at_most=min(r, k),
                        best_at_used=float(curve[m]),
                    )
                )
                arrays[stem + "_used" + str(k)] = active
            summary = {
                p: {
                    k: sum(c[k] for c in cells if c["pct"] == p)
                    for k in (
                        "cap",
                        "used",
                        "net",
                        "bound_fixed",
                        "bound_at_most",
                        "best_at_used",
                    )
                }
                for p in (5, 10, 20, 50)
            }
            report[dataset] = dict(summary=summary, cells=cells)
            print(dataset, summary)
        results = report
    else:
        for k, v in results.items():
            print(k, v["by_budget"][10])
    np.savez_compressed(out / "ranking.npz", **arrays)
    (out / "metrics.json").write_text(json.dumps(results, indent=2, allow_nan=False))
