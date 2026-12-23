"""Matched within-call stop timing and test-time temporal ensembling."""

from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from .decisions import get, sha, write
from .metrics import compare, resample

groups = ["h5", "h10", "te"]
arms = ["cut", "one", "end", "full"]
components = ["goal", "command", "support", "clear", "still", "shift", "lift"]


def loadblocks(folder):
    z = {}
    for t in range(27):
        with np.load(folder / f"t{t:02d}.npz", allow_pickle=False) as f:
            assert (f["id"][:, 0] == t).all() and f["y"].shape == (80, 4, 3, 2)
            for k in f.files:
                z.setdefault(k, []).append(f[k])
    x = {k: np.concatenate(v) for k, v in z.items()}
    assert len(x["id"]) == 2160
    out = {}
    for mode, h in zip(groups, [5, 10, 0]):
        i = (x["id"][:, 1] >= 65) & (x["id"][:, 2] == h)
        q = {k: a[i] for k, a in x.items()}
        assert q["id"].tolist() == [[t, b, h] for t in range(27) for b in range(65, 81)]
        assert np.all(q["cost"] <= q["total"]) and np.all((q["tail"] > 0) == q["eligible"])
        out[mode] = q
    for m in groups:
        assert np.array_equal(out[m]["stamp"], out["h5"]["stamp"])
    return out


def p_exact(win, loss):
    return 1.0 if win == loss == 0 else float(binomtest(win, win + loss, 0.5).pvalue)


def audit_group(q, panel, filters):
    data = {}
    summary = {}
    within = {}
    cid = q["h5"]["id"][:, 0][filters]
    w = resample(cid)
    for h in groups:
        d = {k: v[filters] for k, v in q[h].items()}
        summary[h] = {
            "early": int(d["eligible"].sum()),
            "total": len(cid),
            "mean_open_length": float(d["tail"][d["tail"] > 0].mean())
            if (d["tail"] > 0).any()
            else 0.0,
        }
        ref = d["y"][:, 3, 2, 0].astype(float)
        for j, r in enumerate(arms):
            y = d["y"][:, j, 2, 0].astype(float)
            n = d["total"] if j == 3 else d["cost"]
            rec = dict(hit=y, calls=n, loss=ref * (1 - y), gain=(1 - ref) * y)
            data[h + r] = rec
            tgt = d["why"][:, j]
            assert (tgt.all(1) == y).all()
            summary[h][r] = dict(
                success=int(y.sum()),
                n=len(n),
                calls=int(n.sum()),
                mean=float(n.mean()),
                win=int(rec["gain"].sum()),
                loss=int(rec["loss"].sum()),
                goal=int(d["y"][:, j, 2, 1].sum()),
                clock=d["y"][:, j, :, 0].sum(0).tolist(),
                failed=dict(zip(components, (~tgt).sum(0).tolist())),
            )
        for key in ["cut", "one", "full"]:
            delta = compare(data[h + key], data[h + "end"], w)
            if key != "full":
                assert delta["extra_calls"] == 0
            flip = data[h + key]["hit"] - data[h + "end"]["hit"]
            delta["task_flips"] = [
                [int((flip[cid == t] > 0).sum()), int((flip[cid == t] < 0).sum())]
                for t in np.unique(cid)
            ]
            delta["task_direction"] = [
                sum(x > y for x, y in delta["task_flips"]),
                sum(x < y for x, y in delta["task_flips"]),
            ]
            delta["sign_p"] = p_exact(*delta["task_direction"])
            within[h + "_" + key + "_vs_end"] = delta
        if h != "te":
            z = panel["rules"][
                "all-"
                + h[1:]
                + "-"
                + ("both" if filters.all() else "Room" if (cid < 17).all() else "Bowl")
            ]
            for x, y in [("full", "full"), ("end", "open0")]:
                assert (
                    z[y]["hit"]["total"] == summary[h][x]["success"]
                    and z[y]["calls"]["total"] == summary[h][x]["calls"]
                )
    for a, b in [
        ("tefull", "h5full"),
        ("teend", "h5end"),
        ("h10end", "h5end"),
        ("h10end", "h5full"),
        ("h10end", "h10full"),
        ("h5end", "h10full"),
        ("h5end", "h5full"),
        ("teend", "tefull"),
    ]:
        within[a + "_vs_" + b] = compare(data[a], data[b], w)
    return dict(summary=summary, contrasts=within)


def supplement(path, first, lock):
    assert get(first)["source"]["lock"] == sha(lock)
    ref = get(first)
    data = loadblocks(path)
    t = data["h5"]["id"][:, 0]
    stats = {
        k: audit_group(data, ref, m)
        for k, m in [("both", t >= 0), ("Room", t < 17), ("Bowl", t >= 17)]
    }
    stats["raw"] = {p.name: sha(p) for p in sorted(path.glob("t*.npz"))}
    return stats


if __name__ == "__main__":
    import sys

    a, b, c, d = map(Path, sys.argv[1:])
    z = supplement(a, b, c)
    write(d, z)
    for key in groups:
        r = z["both"]["summary"][key]
        print(key, [(x, r[x]["success"], round(r[x]["mean"], 2)) for x in arms])
