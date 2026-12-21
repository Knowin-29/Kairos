"""Fit policies from the original training partition and evaluate paired actions."""

import json

import numpy as np

from .core import (
    SEEDS,
    apply_kairos_group,
    bootstrap_ci_bowl,
    bootstrap_ci_room,
    build_features,
    calibrate_kairos_group,
    fit_base_action_probs,
    load_all_data,
    predict_base_probs,
)


def run(root, out, tag):
    room = tag == "room"
    d = load_all_data(root / "events")
    x = d["x_room" if room else "x_te"]
    y = d["s_room" if room else "y_te"]
    xt = d["x_tr"]
    yt = d["y_tr"]
    live = x[..., 57] > 0
    lt = xt[..., 57] > 0
    V = build_features(xt)[0]
    W = build_features(x)[0]
    if room:
        X = build_features(xt, d["g_tr"], d["moment"])[0]
        T = build_features(x, d["g_room"], d["moment"])[0]
    else:
        X, T = V, W
    assert y.shape == ((17, 16, 3, 3) if room else (10, 48, 3, 3))
    assert np.all(y[~live] == y[~live, :1, :1])
    assert set(np.unique(y)) == {0.0, 1.0}
    shape = (len(SEEDS), *y.shape[:-1])
    pol = {
        k: np.zeros(shape, dtype=np.int8)
        for k in (
            "rule",
            "raw",
            "price_only",
            "fallback_only",
            "full",
            "entropy",
            "entropy_matched",
            "mlp",
            "immediate",
            "mask",
            "read",
            "oracle",
        )
    }
    pol["oracle"][:] = y.argmax(-1)
    pol["mask"][:] = live[..., None]
    pol["read"][:] = live[..., None] * 2
    folds = (
        [(np.arange(10), np.arange(17))]
        if room
        else [(np.arange(1 - k, 10, 2), np.arange(k, 10, 2)) for k in (0, 1)]
    )
    frozen = []
    models = {}

    def entropy(p):
        return -(p * np.log(np.clip(p, 1e-12, 1.0))).sum(-1)

    for i, seed in enumerate(SEEDS):
        for fold, (tr, te) in enumerate(folds):
            key = f"s{seed}_f{fold}"
            M = lt[tr]
            N = live[te]
            for name, A, B in [("entropy", V, W), ("entropy_matched", X, T)]:
                net = fit_base_action_probs(
                    A[tr][M].reshape(-1, A.shape[-1]),
                    yt[tr][M].reshape(-1, 3),
                    seed=seed + 10 * fold,
                )
                p = predict_base_probs(net, A[tr][M].reshape(-1, A.shape[-1]))
                tau = float(np.median(entropy(p)))
                for a, b in dict(net, tau=tau).items():
                    models[key + "_" + name + "_" + a] = b
                pp = predict_base_probs(net, B[te].reshape(-1, B.shape[-1])).reshape(
                    len(te), x.shape[1], 3, 3
                )
                pol[name][i, te] = np.where(
                    N[..., None], np.where(entropy(pp) > tau, 2, pp.argmax(-1)), 0
                )
                if name == "entropy_matched":
                    pol["mlp"][i, te] = np.where(N[..., None], pp.argmax(-1), 0)
            for t in range(3):
                for price in (True, False):
                    cal = calibrate_kairos_group(
                        X[tr, :, t],
                        yt[tr, :, t],
                        M,
                        reg=48.0 if room else 120.0,
                        seed=seed + 10 * fold + t,
                        price=price,
                    )
                    log = {
                        k: (None if np.isinf(v) else v)
                        for k, v in cal.items()
                        if k != "models"
                    }
                    log.update(
                        seed=seed,
                        fold=fold,
                        t=t,
                        price=price,
                        train_tasks=tr.tolist(),
                        test_tasks=te.tolist(),
                    )
                    frozen.append(log)
                    if price:
                        for j, m in enumerate(cal["models"]):
                            for a, b in m.items():
                                models[f"{key}_t{t}_m{j}_{a}"] = b
                        pol["rule"][i, te, :, t] = np.where(N, cal["a_fixed"], 0)
                    for shrink in (True, False):
                        name = {
                            (1, 1): "full",
                            (1, 0): "price_only",
                            (0, 1): "fallback_only",
                            (0, 0): "raw",
                        }[price, shrink]
                        pol[name][i, te, :, t] = apply_kairos_group(
                            cal, T[te, :, t], N, price, shrink
                        )
    np.savez_compressed(out / "policies.npz", **models)
    (out / "calibration.json").write_text(json.dumps(frozen, indent=2, allow_nan=False))
    np.savez_compressed(out / "paired.npz", y=y, live=live, seeds=SEEDS, **pol)
    boot = bootstrap_ci_room if room else bootstrap_ci_bowl

    def utility(a):
        return np.take_along_axis(y[None], a[..., None], -1)[..., 0]

    def delta(z):
        q = z.mean((0, 2)) * 100
        return dict(pp=float(q.mean()), ci=boot(q))

    result = dict(
        dataset=tag,
        seeds=SEEDS,
        live=int(live.sum()),
        n=live.size,
        methods={},
        contrasts={},
    )
    for name, a in pol.items():
        u = utility(a)
        ms = u.mean((1, 2, 3)) * 100
        diff = u - y[None, ..., 0]

        def counts(cond):
            return np.sum(cond, axis=(1, 2)).mean(0).tolist()

        result["methods"][name] = dict(
            mean=float(ms.mean()),
            std=float(ms.std(ddof=1)),
            by_seed=ms.tolist(),
            window=(u.mean((0, 1, 2)) * 100).tolist(),
            ci=boot(u.mean((0, 2)) * 100),
            waits=counts(a > 0),
            rescues=counts(diff > 0),
            harms=counts(diff < 0),
            deviations=counts(a != pol["rule"]),
            wait_pct_live=(np.array(counts(a > 0)) * 100 / live.sum()).tolist(),
            wait_pct_all=(np.array(counts(a > 0)) * 100 / live.size).tolist(),
        )
        result["contrasts"]["full-" + name] = delta(utility(pol["full"]) - u)
    for name, ab in [
        ("read_vs_mask", (2, 1)),
        ("mask_vs_immediate", (1, 0)),
        ("read_vs_immediate", (2, 0)),
    ]:
        z = y[..., ab[0]] - y[..., ab[1]]
        result[name] = dict(
            rescues=(z > 0).sum((0, 1)).tolist(),
            harms=(z < 0).sum((0, 1)).tolist(),
            net_pp=(100 * z.mean((0, 1))).tolist(),
        )
    (out / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(tag, {k: round(v["mean"], 3) for k, v in result["methods"].items()})
