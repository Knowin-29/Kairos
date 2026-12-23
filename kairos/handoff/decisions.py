"""Sequential handoff from a frozen manipulation policy. Shape conventions in docs/placement.md."""

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import binom

ROOT = Path(__file__).resolve().parent
SEED = 45239
COSTS = np.r_[0.0, np.geomspace(0.1, 1024, 41)]
SAFE_MAX = 0.02
NAMES = ["open", "rise", "hold"]


def get(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(p, d):
    Path(p).write_text(json.dumps(d, indent=2, allow_nan=False, ensure_ascii=False) + "\n")


def readpart(directory, part, ts, h):
    roots = [directory / f"{part}-{t:02d}.npz" for t in ts]
    data = {}
    for p, t in zip(roots, ts, strict=True):
        with np.load(p, allow_pickle=False) as r:
            assert (r["id"][:, 0] == t).all()
            i = r["id"][:, 2] == h
            for k in (
                "id",
                "feat",
                "phi",
                "query",
                "mask",
                "clock",
                "full",
                "fixed",
                "y",
                "instant",
                "hold",
            ):
                data.setdefault(k, []).append(r[k][i])
    d = {k: np.concatenate(z) for k, z in data.items()}
    init = {"fit": list(range(17, 25)), "cal": list(range(41, 49)), "test": list(range(65, 81))}[
        part
    ]
    assert d["id"].tolist() == [[t, i, h] for t in ts for i in init]
    assert np.array_equal(d["mask"], d["clock"] < 260)
    return d


def features(d, ab="all"):
    x = d["feat"]
    if ab == "clock":
        return x[:, :, :3]
    if ab == "hand":
        return x[:, :, :14]
    if ab == "pose":
        return x[:, :, :24]
    if ab == "physical":
        return x
    if ab == "vision":
        return d["phi"]
    raise ValueError(ab)


def scale(a, b):
    mean = a.mean(0)
    std = a.std(0)
    std[std < 1.0e-6] = 1
    return tuple(np.clip((z - mean) / std, -5.0, 5.0) for z in (a, b))


def smoothing(x, y, mx, my, remove_self):
    # Calibrate the distance scale on fit points alone. Query rows are always unseen.
    a = np.where(mx)[0]
    b = np.where(my)[0]
    out = np.zeros((len(y), len(x)), np.float64)
    if len(a) < 2 or not len(b):
        return out
    v, w = scale(x[a], y[b])
    dist = cdist(w, v, "sqeuclidean") / v.shape[1]
    if remove_self:
        dist[b[:, None] == a[None, :]] = np.inf
    # Stable local smoothing over the nearest fit trajectories with the same opportunity.
    k = min(24, len(a) - int(remove_self))
    idx = np.argpartition(dist, k - 1, axis=1)[:, :k]
    near = np.take_along_axis(dist, idx, axis=1)
    w = np.exp(-2 * near / np.maximum(near.max(1, keepdims=True), 1.0e-5))
    out[b[:, None], a[idx]] = w / w.sum(1, keepdims=True)
    return out


def kernel(fit, obs, ab="joint"):
    f = features(fit, "physical" if ab == "joint" else ab)
    q = features(obs, "physical" if ab == "joint" else ab)
    v = features(fit, "vision") if ab == "joint" else None
    z = features(obs, "vision") if ab == "joint" else None
    result = []
    for x in range(5):
        m = fit["mask"][:, x]
        r = obs["mask"][:, x]

        def one(u, t):
            return np.vstack(
                [smoothing(u[:, x], u[:, x], m, m, True), smoothing(u[:, x], t[:, x], m, r, False)]
            )

        P = one(f, q)
        if ab == "joint":
            P = 0.7 * P + 0.3 * one(v, z)
        result.append(P)
    return result


def savings(d):
    return (260.0 - d["clock"]) / 240


def optimize(fit, obs, K, *, target="lost", seq=True, motion=(0, 1), first=False):
    # The hard action is assigned only from information available at that boundary.
    # One trajectory supplies all potential tails. Use late-to-early fitted continuation.
    y = fit["y"][:, :, :, 2, 0].astype(float)
    full = fit["full"][:, 2, 0, None, None]
    loss = {"lost": full * (1 - y), "failed": 1 - y, "gain": full - y}[target]
    n = len(y)
    m = len(obs["id"])
    L = len(COSTS)
    code = np.full((n + m, L), -1, int)
    future = np.zeros((n, L))
    saving = np.vstack([savings(fit), savings(obs)])
    valid = np.vstack([fit["mask"], obs["mask"]])
    for j in [0] if first else range(4, -1, -1):
        weights = K[j]
        penalties = weights @ loss[:, j, list(motion)]
        best = np.argmin(penalties, axis=1)
        option = np.array(motion)[best]
        now = saving[:, j, None] - penalties.min(1, keepdims=True) * COSTS[None, :]
        # Move the timing of every later decision to this prefix's clock. A neighbor that
        # still has 12 extra blocks cannot save that many on a prefix with 4 blocks left.
        later = np.zeros_like(now)
        if seq and j < 4:
            chosen = code[:n] // 3
            active = chosen >= 0
            offsets = np.array([0, 1, 2, 4, 8])
            # For each possible later opportunity, transport only its delay and paired outcome.
            for u in range(j + 1, 5):
                at = (chosen == u) & active
                if not at.any():
                    continue
                remaining = saving[:, j, None] - (offsets[u] - offsets[j]) * fit["id"][0, 2] / 240
                value = weights @ (at * (future - saving[:n, u, None]))
                later += np.where(
                    remaining > 1.0e-10, (weights @ at.astype(float)) * remaining + value, 0.0
                )
        # At any boundary, continuing the original policy is also an option.
        choose = (
            (now > np.maximum(0.0, later) + 1e-10)
            & valid[:, j, None]
            & (weights.sum(1)[:, None] > 0.5)
        )
        code = np.where(choose, 3 * j + option[:, None], code)
        if seq:
            realized = saving[:n, j, None] - loss[np.arange(n), j, option[:n], None] * COSTS
            future = np.where(choose[:n], realized, future)
    return code[n:]


def truth_arrays(d):
    y = d["y"]
    n = len(y)
    # -1 denotes continued control, 0–14 the five chances and three terminal actions,
    # 15–17 are fixed stops with the last gripper command.
    y = np.concatenate([y.reshape(n, 15, 3, 2), d["fixed"], d["full"][:, None]], axis=1).astype(
        float
    )
    times = np.column_stack(
        [np.repeat(d["clock"], 3, axis=1), np.tile([140, 180, 220, 260], (n, 1))]
    )
    return y, times


def readout(d, code, charge=0):
    if code.ndim == 1:
        code = code[:, None]
    assert code.shape[0] == len(d["id"]) and np.all((code >= -1) & (code <= 17))
    Y, times = truth_arrays(d)
    ix = np.arange(len(Y))[:, None]
    tick = times[ix, code]
    assert ((code < 0) == (tick == 260)).all()
    n = (tick - 20) // d["id"][:, 2, None] + charge * (code >= 0)
    assert (n <= 240 // d["id"][:, 2, None]).all()
    base = Y[:, -1, 2, 0, None]
    z = Y[ix, code, 2, 0]
    nativ = Y[ix, code, 2, 1]
    return dict(
        calls=n,
        hit=z,
        native=nativ,
        early180=Y[ix, code, 0, 0],
        early220=Y[ix, code, 1, 0],
        loss=base * (1 - z),
        gain=(1 - base) * z,
        stop=(code >= 0).astype(float),
        failure=(code >= 0) * (1 - z),
        tick=tick,
    )


def select(d, code, charge=0, risk=SAFE_MAX):
    v = readout(d, code, charge)
    hazard = v["loss"].mean(0)
    idx = np.flatnonzero(hazard <= risk + 1.0e-12)
    if not idx.size:
        return -1
    return int(
        min(idx, key=lambda j: (v["calls"][:, j].sum(), hazard[j], -v["hit"][:, j].sum(), j))
    )


def rules(d):
    eligible = d["mask"]
    n = len(eligible)
    base = {"full": np.full(n, -1, int)}
    for j, t in enumerate([140, 180, 220]):
        base["time" + str(t)] = np.full(n, 15 + j, int)
    for j, delay in enumerate([0, 1, 2, 4, 8]):
        for a, key in enumerate(NAMES):
            base[key + str(delay)] = np.where(eligible[:, j], j * 3 + a, -1)
    return base


def score_grid(x, mask, open_hand, kind=2, jump=0):
    # Returning a matrix for a family of sequential stopping times, never using labels.
    p = np.array(
        [
            0.01,
            0.05,
            0.1,
            0.2,
            0.3,
            0.4,
            0.5,
            0.6,
            0.65,
            0.7,
            0.75,
            0.8,
            0.825,
            0.85,
            0.875,
            0.9,
            0.925,
            0.95,
            0.96,
            0.97,
            0.98,
            0.99,
            0.995,
            1,
            1.05,
            1.1,
            1.2,
            1.3,
        ]
    )
    good = mask[:, :, None] & (x[:, :, None] >= p)
    out = []
    labels = []
    for gate in (False, True):
        running = np.zeros((len(x), len(p)), int)
        fire = np.full((len(x), len(p), 4), -1, int)
        for j in range(5):
            running = np.where(good[:, j], running + 1, 0)
            accept = (running[:, :, None] >= np.arange(1, 5)) & (fire == -1)
            if gate:
                accept &= open_hand[:, j, None, None]
            fire[accept] = 3 * j + kind
        out.append(fire.reshape(len(x), -1))
        labels.extend([[float(t), k, gate] for t in p for k in range(1, 5)])
    return np.column_stack(out), labels


def fixseq(d, code, alpha=0.05, delta=0.10):
    # Fixed-sequence sensitivity per Yang et al., with 4+4 calibration starts per task.
    v = readout(d, code, 1)
    i = d["id"][:, 1] <= 44
    risk = v["loss"][i].sum(0)
    speed = v["calls"][i].mean(0)
    fired = v["stop"][i].mean(0)
    order = sorted(np.where(fired >= 0.05)[0], key=lambda j: (risk[j], speed[j], j))
    passed = []
    for j in order:
        p = binom.cdf(v["loss"][~i, j].sum(), int((~i).sum()), alpha)
        if p > delta:
            break
        passed.append(j)
    if not passed:
        return -1
    return int(min(passed, key=lambda j: (v["calls"][:, j].mean(), j)))
