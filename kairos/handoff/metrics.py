"""Paired metrics, start-matched comparisons, and complementary headroom for executable exit motions."""

from pathlib import Path

import numpy as np
from scipy.stats import beta

from .compare import SPLITS
from .decisions import NAMES, SAFE_MAX, SEED, get, readout, readpart, sha, write

NBOOT = 10000


def resample(taskid, seed=SEED):
    tasks = np.unique(taskid)
    rng = np.random.default_rng(seed)
    # Resample tasks as units and preserve suite size. Each initialization inherits the task weight.
    out = np.zeros((NBOOT, len(taskid)), np.float32)
    for part in [tasks[tasks < 17], tasks[tasks >= 17]]:
        if len(part) == 0:
            continue
        w = rng.multinomial(len(part), np.full(len(part), 1 / len(part)), NBOOT)
        for i, t in enumerate(part):
            out[:, taskid == t] = w[:, i, None]
    return (out / len(taskid)).astype(float)


def arr(d, code, charge):
    a = readout(d, code, charge)
    return {k: v.ravel() for k, v in a.items()}


def summarize(v, full, code, w):
    n = len(code)
    calls = v["calls"]
    base = full["calls"]
    rec = {}
    for k, scale in [
        ("hit", 100),
        ("native", 100),
        ("early180", 100),
        ("early220", 100),
        ("calls", 1),
        ("loss", 100),
        ("gain", 100),
    ]:
        a = v[k].astype(float)
        x = (a - full[k]) * scale
        rec[k] = dict(
            total=int(a.sum()),
            mean=float(a.mean() * scale),
            diff=float(x.mean()),
            ci=np.quantile(w @ x, [0.025, 0.975]).tolist(),
        )
    losses = int(v["loss"].sum())
    assert v["hit"].sum() == full["hit"].sum() + v["gain"].sum() - losses
    hit = (full["hit"] == 1) & (v["hit"] == 1)
    rec.update(
        n=n,
        stops=int(v["stop"].sum()),
        failed_stops=int(v["failure"].sum()),
        switches=[int(((code >= 0) & (code < 15) & (code % 3 == j)).sum()) for j in range(3)],
        at=[int(((code >= 0) & (code // 3 == j)).sum()) for j in range(5)],
        saved=int((base - calls).sum()),
        saved_pct=float(100 * (base - calls).sum() / base.sum()),
        retained=int(hit.sum()),
        savings_on_preserved=int((base[hit] - calls[hit]).sum()),
        empirical_ok=bool(losses / n <= SAFE_MAX),
        binomial_sensitivity_ucb=float(beta.ppf(0.95, losses + 1, n - losses) * 100)
        if losses < n
        else 100.0,
    )
    return rec


def compare(a, b, w):
    v = a["hit"] - b["hit"]
    d = a["calls"] - b["calls"]
    return dict(
        extra=int(v.sum()),
        won=int((v > 0).sum()),
        lost=int((v < 0).sum()),
        pp=float(v.mean() * 100),
        ci=np.quantile(w @ (100 * v), [0.025, 0.975]).tolist(),
        extra_calls=float(d.mean()),
        call_ci=np.quantile(w @ d, [0.025, 0.975]).tolist(),
    )


def limit(d):
    y = d["y"][:, :, :2, 2, 0].astype(bool) & d["mask"][:, :, None]
    orig = d["full"][:, 2, 0].astype(bool)
    first = y[:, 0, :]
    first_hold = first[:, 0]
    timely = y[:, :, 0].any(1)

    def total(hit):
        return int((hit | orig).sum())

    def fastest(pred):
        viable = (pred | ~orig[:, None]) & d["mask"]
        return float(
            (np.min(np.where(viable, d["clock"], 260), axis=1) - 20).mean() / d["id"][0, 2]
        )

    return dict(
        full=int(orig.sum()),
        eligible=int(d["mask"][:, 0].sum()),
        first_open=total(first_hold),
        first_either=total(first.any(1)),
        later_open=total(timely),
        any=total(y.any((1, 2))),
        clock_open=fastest(y[:, :, 0]),
        clock_either=fastest(y.any(2)),
        first_only_open=int((first[:, 0] & ~first[:, 1]).sum()),
        first_only_rise=int((~first[:, 0] & first[:, 1]).sum()),
        ever_diff=int(((y[:, :, 0] != y[:, :, 1]) & d["mask"]).any(1).sum()),
        later_correct=int((~first_hold & timely).sum()),
        later_spoiled=int((first_hold & ((~y[:, :, 0]) & d["mask"]).any(1)).sum()),
        recoverable=int((~first_hold & orig & d["mask"][:, 0]).sum()),
        persistent=int((~first_hold & ~orig & d["mask"][:, 0]).sum()),
    )


def frontier(data, chosen):
    # Optimistic comparison with a mixture of two simple rules fitted directly on the test set.
    # Diagnostic upper envelope of mixtures.
    rulesets = (
        ["full"]
        + ["time" + str(t) for t in (140, 180, 220)]
        + [m + str(k) for m in NAMES for k in (0, 1, 2, 4, 8)]
    )
    ref = data[chosen]["calls"].mean()
    best = None
    loss = None
    for a in rulesets:
        for b in rulesets:
            x = data[a]
            y = data[b]
            c0 = x["calls"].mean()
            c1 = y["calls"].mean()
            if c0 > ref or c1 < ref:
                continue
            p = (ref - c0) / (c1 - c0) if c0 != c1 else 0.0
            s = float((1 - p) * x["hit"].sum() + p * y["hit"].sum())
            losses = float((1 - p) * x["loss"].sum() + p * y["loss"].sum())
            if best is None or best["hits"] < s:
                best = dict(a=a, b=b, p=float(p), hits=s)
            if loss is None or loss["lost"] > losses:
                loss = dict(a=a, b=b, p=float(p), lost=losses)
    return dict(best=best, least_loss=loss)


def tally(directory, lockfile, run):
    lock = get(lockfile)
    origin = get(run / "source.json")
    assert origin["lock"] == sha(lockfile)
    assert all(sha(directory / k) == v for k, v in origin["test"].items())
    result = {
        "source": origin,
        "rules": {},
        "comparisons": {},
        "attainable": {},
        "fixed_hull": {},
        "tasks": {},
        "cross_frequency": {},
    }
    for split, (_, test) in SPLITS.items():
        for h in [5, 10]:
            key = f"{split}-{h}"
            params = lock["selections"][key]
            d = readpart(directory, "test", test, h)
            with np.load(run / f"{key}.npz", allow_pickle=False) as f:
                code = {n: f[n] for n in f.files}
            for suite, mask in [
                ("both", np.ones(len(d["id"]), bool)),
                ("Room", d["id"][:, 0] < 17),
                ("Bowl", d["id"][:, 0] >= 17),
            ]:
                if (split != "all" and suite != "both") or not mask.any():
                    continue
                part = key + "-" + suite
                q = {k: v[mask] for k, v in d.items()}
                w = resample(q["id"][:, 0])
                a = {k: arr(q, c[mask], params[k]["charge"]) for k, c in code.items()}
                s = {k: summarize(v, a["full"], code[k][mask], w) for k, v in a.items()}
                result["rules"][part] = s
                result["attainable"][part] = limit(q)
                result["fixed_hull"][part] = frontier(a, "paired")
                result["comparisons"][part] = {k: compare(a["paired"], a[k], w) for k in a}
                if split == "all" and suite == "both":
                    per = []
                    for task in test:
                        i = q["id"][:, 0] == task
                        per.append(
                            {
                                n: dict(
                                    success=int(v["hit"][i].sum()),
                                    calls=int(v["calls"][i].sum()),
                                    lost=int(v["loss"][i].sum()),
                                    gains=int(v["gain"][i].sum()),
                                )
                                for n, v in a.items()
                            }
                        )
                    result["tasks"][key] = per
                    if h == 5:
                        first = a
                        ids = q["id"][:, :2]
                    else:
                        assert np.array_equal(q["id"][:, :2], ids)
                        for A in ["paired", "full", "simple", "hold30", "terminal", "open0"]:
                            result["cross_frequency"][A + "10_vs_full5"] = compare(
                                a[A], first["full"], w
                            )
                            result["cross_frequency"]["paired5_vs_" + A + "10"] = compare(
                                first["paired"], a[A], w
                            )
    return result


if __name__ == "__main__":
    import sys

    directory, lockfile, run = map(Path, sys.argv[1:])
    z = tally(directory, lockfile, run)
    write(run / "summary.json", z)
    for k in z["rules"]:
        s = z["rules"][k]
        print(
            k,
            [
                (m, s[m]["hit"]["total"], round(s[m]["calls"]["mean"], 2), s[m]["loss"]["total"])
                for m in ("full", "simple", "open0", "hold30", "paired")
            ],
        )
