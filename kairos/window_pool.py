"""Counterfactual allocation across deadlines at an identical request count.

Every entry is a start paired with a deadline. Three windows from the same start share a trajectory. All starts stay
inside their own test fold. Quotas never move between evaluation folds.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .budget import top
from .core import build_features, fit_ridge_flip, load_all_data, predict_flip
from .discordance import FRACTIONS, factor


def allocate(scores, fraction, pool, positive=False):
    """Copy the sum of the three within-window quotas into the pooled rule."""
    if scores.ndim != 2 or scores.shape[1] != 3:
        raise ValueError("Expected one row per eligible start with three scores")
    k = len(scores) * fraction // 100
    if pool:
        return top(scores.ravel(), 3 * k, positive).reshape(scores.shape)
    return np.column_stack([top(s, k, positive) for s in scores.T])


def evaluate(scores, z, fraction, pool, positive):
    w = allocate(scores, fraction, pool, positive)
    return dict(
        calls=int(round(w.sum())),
        allocation=w.sum(axis=0).tolist(),
        rescues=float(w[z > 0].sum()),
        harms=float(w[z < 0].sum()),
        gain=float((w * z).sum()),
    )


def calibration(train, outcomes, query, reg):
    """Recreate the signed comparator and apply both Bernoulli fits."""
    y = outcomes.astype(float)
    fitted = fit_ridge_flip(train, y, reg=reg)
    direct = predict_flip(fitted, query)[:, 2]

    def standardize(x):
        s = np.clip((x - fitted["mu"]) / fitted["sd"], -5, 5)
        return np.column_stack((np.ones(len(x)), s))

    z = y[:, 2] - y[:, 0]
    q, p = factor(standardize(train), z, standardize(query))
    return dict(
        signed=direct, factored=q * (2 * p - 1), frequency=q, direction=2 * p - 1
    )


def run(root, out, reference=None):
    out.mkdir(exist_ok=True, parents=True)
    data = load_all_data(root / "events")
    results = {}
    for name in ["room", "bowl"]:
        room = name == "room"
        x, y = data["x_tr"], data["y_tr"]
        xt = data["x_room" if room else "x_te"]
        yt = data["s_room" if room else "y_te"]
        a, b = (x[..., 57] > 0), (xt[..., 57] > 0)
        if room:
            inputs, evaluation = [
                build_features(xi, data["g_" + key], data["moment"])[0]
                for xi, key in [(x, "tr"), (xt, "room")]
            ]
            folds = [(np.arange(10), np.arange(17))]
        else:
            inputs, evaluation = build_features(x)[0], build_features(xt)[0]
            folds = [(np.arange(1 - r, 10, 2), np.arange(r, 10, 2)) for r in [0, 1]]
        per_fold, result = [], {}
        for k, (fit, test) in enumerate(folds):
            u = y[fit][a[fit]].astype(float)
            v = yt[test][b[test]].astype(float)
            z = v[:, :, 2] - v[:, :, 0]
            fitted = []
            for j in range(3):
                scores = calibration(
                    inputs[fit, :, j][a[fit]],
                    u[:, j],
                    evaluation[test, :, j][b[test]],
                    48 if room else 120,
                )
                if reference is not None:
                    key = f"{name}_{k}_{j}"
                    np.testing.assert_array_equal(v[:, j], reference[key + "_targets"])
                    np.testing.assert_allclose(
                        scores["signed"], reference[key + "_signed"], atol=1e-8, rtol=0
                    )
                fitted.append(scores)
            ranks = {k: np.column_stack([s[k] for s in fitted]) for k in fitted[0]}
            ranks["oracle"] = z
            per_fold.append(ranks)
        for fraction in FRACTIONS:
            entries = {}
            for method in per_fold[0]:
                values = {}
                for pool in (False, True):
                    for positive in (False, True):
                        key = ("pooled" if pool else "separate") + (
                            "_cap" if positive else "_quota"
                        )
                        records = [
                            evaluate(r[method], r["oracle"], fraction, pool, positive)
                            for r in per_fold
                        ]
                        total = {
                            k: sum(r[k] for r in records)
                            for k in ("calls", "rescues", "harms", "gain")
                        }
                        total["allocation"] = np.sum(
                            [r["allocation"] for r in records], axis=0
                        ).tolist()
                        assert np.isclose(
                            total["gain"], total["rescues"] - total["harms"]
                        )
                        values[key] = total
                assert (
                    values["separate_quota"]["calls"] == values["pooled_quota"]["calls"]
                )
                entries[method] = values
            result[str(fraction)] = entries
        results[name] = result
    (out / "windows.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.data, args.out)
