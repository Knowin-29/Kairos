"""Estimate whether correctness changes, then which estimate is correct.

All predictors at assignment time depend on the box, exposed camera parameters
and the first XYZ estimate. Only calibration outcomes train the ranking models.
"""

import json
from pathlib import Path
import re

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .budget import top


FRACTIONS = (5, 10, 20, 50)
PENALTY = 20.0


def masked_features(data, known):
    x = data[:, :8].copy()
    x[~known, 4:8] = 0.0
    return np.column_stack((x, known.astype(float)))


def augmented(x, direct):
    """Only project a box when the camera is visible."""
    available = x[:, 8].astype(bool)
    z = np.maximum(direct[:, 2:3], 1e-3)
    ray = direct[:, :2] / z
    residual = np.zeros_like(ray)
    a = x[available]
    residual[available] = np.abs(ray[available] - (a[:, :2] - a[:, 6:8]) / a[:, 4:6])
    size = np.maximum(x[:, 2:4], 1e-6)
    shape = np.log(size[:, :1] / size[:, 1:2])
    return np.column_stack((x, z, np.abs(ray), residual, shape))


def quadratic(x, fit):
    i, j = np.triu_indices(x.shape[1])
    terms = np.column_stack((x, x[:, i] * x[:, j]))
    avg = terms[fit].mean(0)
    sd = np.maximum(terms[fit].std(0), 1e-6)
    return np.column_stack((np.ones(len(x)), np.clip((terms - avg) / sd, -5, 5)))


def ridge(a, fit, y):
    reg = PENALTY * np.eye(a.shape[1])
    reg[0, 0] = 0
    x = a[fit]
    return a @ np.linalg.solve(x.T @ x + reg, x.T @ y)


def binary(x, y):
    """Penalized Bernoulli likelihood with an unpenalized intercept."""
    y = np.asarray(y, dtype=float)
    if not 0 < y.sum() < len(y):
        raise ValueError("Each calibration task needs both classes")

    def objective(beta):
        eta = x @ beta
        reg = beta.copy()
        reg[0] = 0
        loss = np.logaddexp(0, eta).sum() - y @ eta + PENALTY * (reg @ reg) / 2
        return float(loss), x.T @ (expit(eta) - y) + PENALTY * reg

    result = minimize(
        objective,
        np.zeros(x.shape[1]),
        jac=True,
        method="L-BFGS-B",
        options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-7},
    )
    if not result.success:
        raise RuntimeError(result.message)
    return result.x


def factor(a, delta, apply):
    changes = delta != 0
    q = expit(apply @ binary(a, changes))
    p = expit(apply @ binary(a[changes], delta[changes] > 0))
    return q, p


def estimate(cal, passed, query):
    """Calibrated scores. passed contains calibration pairs only."""
    if len(cal) != len(passed) or passed.shape[1:] != (2,):
        raise ValueError("Expected one binary outcome pair per calibration row")
    z = passed[:, 1].astype(float) - passed[:, 0]
    entire = np.vstack((cal, query))
    fit = np.arange(len(entire)) < len(cal)
    base = quadratic(entire[:, :9], fit)
    extra = quadratic(entire, fit)
    a, b = base[fit], base[~fit]
    c, d = extra[fit], extra[~fit]
    q0, p0 = factor(a, z, b)
    q, p = factor(c, z, d)
    y = np.column_stack((z, 1 - passed[:, 0]))
    direct = ridge(base, fit, y)[~fit]
    full = ridge(extra, fit, y)[~fit]
    return {
        "factored": q * (2 * p - 1),
        "frequency": q,
        "direction": 2 * p - 1,
        "rescue": q * p,
        "metadata": q0 * (2 * p0 - 1),
        "augmented_ridge": full[:, 0],
        "augmented_risk": full[:, 1],
        "signed": direct[:, 0],
        "risk": direct[:, 1],
    }


def predict(x, xyzray, folds, test, offset, held):
    """Coordinate fit, disjoint calibration, then ranking on unseen inputs."""
    n = len(x)
    cal, evaluate = folds == ((test + offset) % 5), folds == test
    if np.any(cal & evaluate):
        raise ValueError("Calibration and evaluation folds overlap")
    train = ~(cal | evaluate)
    both = np.vstack((x, held))
    design = quadratic(both, np.r_[train, np.zeros(len(held), dtype=bool)])
    mask = np.r_[train, np.zeros(len(held), dtype=bool)]
    pred = ridge(design, mask, xyzray[train])
    direct = pred[:, :3]
    features = augmented(both, direct)
    idx = np.r_[np.flatnonzero(evaluate), np.arange(n, len(both))]
    passed = outcomes(pred[:n][cal], xyzray[cal, :3])
    scores = estimate(features[:n][cal], passed, features[idx])
    return pred[idx], scores


def outcomes(pred, truth):
    xyz = pred[:, :3]
    xyz2 = xyz.copy()
    xyz2[:, :2] = pred[:, 3:] * xyz[:, 2:3]
    errors = np.linalg.norm(np.stack([xyz, xyz2], axis=1) - truth[:, None], axis=2)
    return (errors / truth[:, 2:3] <= 0.1).astype(int)


def requests(scores, folds, pct):
    w = np.zeros_like(scores, dtype=float)
    for f in np.unique(folds):
        mask = folds == f
        w[mask] = top(scores[mask], int(mask.sum()) * pct // 100)
    return w


def interval(folds, groups, values, seed=20122026, draws=5000):
    """Resample whole evaluation components within fold at fixed assignments."""
    rng = np.random.default_rng(seed)
    result = np.zeros((draws, values.shape[1] + 1))
    for f in np.unique(folds):
        use = folds == f
        _, ids = np.unique(groups[use], return_inverse=True)
        n = int(ids.max()) + 1
        sums = np.zeros((n, result.shape[1]))
        sums[:, 0] = np.bincount(ids)
        np.add.at(sums[:, 1:], ids, values[use])
        for start in range(0, draws, 64):
            target = result[start : start + 64]
            idx = (
                rng.integers(n, size=(len(target), n))
                + n * np.arange(len(target))[:, None]
            )
            count = np.bincount(idx.ravel(), minlength=n * len(target))
            target += count.reshape(len(target), n) @ sums
    return np.quantile(result[:, 1:] / result[:, :1] * 100, [0.025, 0.975], axis=0).T


def summarize(passed, scores, folds, groups, primary=False):
    z = passed[:, 1] - passed[:, 0]
    out = dict(
        n=len(z),
        direct=int(passed[:, 0].sum()),
        ray=int(passed[:, 1].sum()),
        rescues=int((z > 0).sum()),
        harms=int((z < 0).sum()),
        quotas={},
    )
    for pct in FRACTIONS:
        w = {k: requests(v, folds, pct) for k, v in scores.items()}
        chosen = w["factored"]
        table = {}
        for k, a in w.items():
            r, h = float(a[z > 0].sum()), float(a[z < 0].sum())
            assert np.isclose(r - h, a @ z) and np.isclose(a.sum(), chosen.sum())
            table[k] = dict(
                rescues=r, harms=h, net=r - h, relative=float((a - chosen) @ z)
            )
        entry = dict(k=round(float(chosen.sum())), methods=table)
        if primary and pct == 10:
            delta = np.column_stack([(u - chosen) * z for u in w.values()])
            ci = interval(folds, groups, delta)
            for i, name in enumerate(w):
                table[name].update(
                    ci95_pp=ci[i].tolist(),
                    relative_pp=float(delta[:, i].mean() * 100),
                    folds=[
                        float(w[name][folds == f] @ z[folds == f])
                        for f in np.unique(folds)
                    ],
                )
        out["quotas"][str(pct)] = entry
    return out


def holdout(root):
    """Reconstruct only box and camera features from evaluation prompts."""
    rows = {}
    with (root / "evaluation.jsonl").open() as file:
        for row in map(json.loads, file):
            if row["task"] != "location":
                continue
            s = row["messages"][0]["content"]
            w, h = map(int, re.search(r"pixels: (\d+), (\d+)\.", s).groups())
            b = json.loads(re.search(r"units: (\[[^\]]+\])", s)[1])
            left, up, right, bottom = np.asarray(b) / 1000
            fields = [(left + right) / 2, (up + bottom) / 2, right - left, bottom - up]
            camera = "Camera intrinsics K in original image pixels: "
            if row["condition"] == "with_k":
                k = json.loads(s.split(camera)[1])
                fields += [k[0][0] / w, k[1][1] / h, k[0][2] / w, k[1][2] / h, 1]
            else:
                assert camera not in s and row["condition"] == "no_k"
                fields += [0] * 5
            if row["id"] in rows:
                raise ValueError("Duplicate query")
            rows[row["id"]] = fields
    ids = sorted(rows)
    inputs = np.asarray([rows[k] for k in ids])
    if not np.isfinite(inputs).all() or (inputs[:, 2:4] <= 0).any():
        raise ValueError("Malformed location prompt")
    return ids, inputs


def run(root, out, extra=None):
    """Rotate every possible test and calibration fold. Offset one is primary."""
    out.mkdir(exist_ok=True, parents=True)
    with np.load(root / "geometry/panel.npz", allow_pickle=False) as f:
        data, folds, groups = f["data"], f["folds"], f["components"]
        known = f["conditioned"].astype(bool)
    if not np.isfinite(data).all() or data.shape != (len(folds), 13):
        raise ValueError("Invalid coordinate array")
    if set(folds) != set(range(5)) or len(set(groups)) != sum(
        len(set(groups[folds == f])) for f in range(5)
    ):
        raise ValueError("A component crosses folds or a fold is empty")
    if not np.all(data[:, 10] > 0) or not np.allclose(
        data[:, 8:10] / data[:, 10:11], data[:, 11:], atol=5.01e-7, rtol=0
    ):
        raise ValueError("Coordinate labels are inconsistent")
    x = masked_features(data, known)
    xyzray = data[:, 8:]
    ids, held = holdout(extra) if extra else ([], np.empty((0, 9)))
    records = dict(rotations={}, components=len(set(groups)))
    for offset in [1, 2, 3, 4]:
        pred = np.zeros_like(xyzray)
        values = {}
        transfer = []
        for f in range(5):
            index = folds == f
            n = int(index.sum())
            new = held if offset == 1 else np.empty((0, 9))
            both, scores = predict(x, xyzray, folds, f, offset, new)
            pred[index] = both[:n]
            for name, score in scores.items():
                values.setdefault(name, np.zeros(len(x)))[index] = score[:n]
            if len(new):
                transfer.append(
                    dict(pred=both[n:], **{k: v[n:] for k, v in scores.items()})
                )
        np.savez_compressed(out / f"rotation-{offset}.npz", pred=pred, **values)
        result = summarize(
            outcomes(pred, xyzray[:, :3]), values, folds, groups, offset == 1
        )
        records["rotations"][str(offset)] = result
        print(
            "rotation",
            offset,
            {
                k: round(v["net"], 2)
                for k, v in result["quotas"]["10"]["methods"].items()
            },
            flush=True,
        )
        if transfer:
            # Average direct XYZ and ray coordinates separately before reconstruction.
            means = {
                k: np.mean([item[k] for item in transfer], axis=0) for k in transfer[0]
            }
            np.savez_compressed(out / "transfer.npz", **means)
            actual = means.pop("pred")
            labels = {q["id"]: q for q in json.loads((extra / "gold.json").read_text())}
            target = np.array([labels[key]["xyz"] for key in ids])
            components = np.array([labels[key]["component"] for key in ids])
            assert np.array_equal(components[0::2], components[1::2])
            assert np.array_equal(held[0::2, :4], held[1::2, :4])
            assert np.array_equal(target[0::2], target[1::2])
            records["transfer"] = {}
            for name, flag in [("with_k", 1), ("no_k", 0)]:
                select = held[:, -1] == flag
                assert select.sum() == len(set(components)) == len(ids) // 2
                y = outcomes(actual[select], target[select])
                records["transfer"][name] = summarize(
                    y,
                    {k: v[select] for k, v in means.items()},
                    np.zeros(len(y)),
                    components[select],
                    True,
                )
    (out / "metrics.json").write_text(
        json.dumps(records, indent=2, allow_nan=False) + "\n"
    )
    return records


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument(
        "--transfer", type=Path, help="Directory containing matched evaluation rows"
    )
    args = cli.parse_args()
    run(args.data, args.out, args.transfer)
