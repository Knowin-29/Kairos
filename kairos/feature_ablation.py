"""Matched exclusions and a pair of unconditional Bernoulli models.

Run after the primary rotations. Each variant shares coordinates, calibration
pairs, assignment counts and the regularization of the primary experiment.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import expit

from .discordance import (
    augmented,
    binary,
    factor,
    masked_features,
    outcomes,
    quadratic,
    ridge,
    summarize,
)


def variants(x, passed, cal, evaluate):
    z = passed[cal, 1] - passed[cal, 0]
    scores = {}
    for name, drop in [
        ("factored", []),
        ("no_depth", [9]),
        ("no_ray", [10, 11]),
        ("no_residual", [12, 13]),
        ("no_aspect", [14]),
        ("no_direct", [9, 10, 11, 12, 13]),
    ]:
        a = quadratic(np.delete(x, drop, axis=1), cal)
        c, t = a[cal], a[evaluate]
        q, p = factor(c, z, t)
        scores[name] = q * (2 * p - 1)
        if name == "factored":
            scores["unconditional"] = expit(t @ binary(c, z > 0)) - expit(
                t @ binary(c, z < 0)
            )
    return scores


def run(root, out):
    with np.load(root / "geometry/panel.npz", allow_pickle=False) as f:
        data, folds, groups = f["data"], f["folds"], f["components"]
        known = f["conditioned"].astype(bool)
    x = masked_features(data, known)
    if sum(len(set(groups[folds == f])) for f in range(5)) != len(set(groups)):
        raise ValueError("A component spans multiple folds")
    report = {}
    for offset in range(1, 5):
        reference = np.load(out / f"rotation-{offset}.npz")
        full = {}
        for j in range(5):
            test, cal = folds == j, folds == (j + offset) % 5
            fit = ~(test | cal)
            pred = ridge(quadratic(x, fit), fit, data[fit, 8:])
            np.testing.assert_allclose(
                pred[test], reference["pred"][test], atol=1e-9, rtol=0
            )
            y = outcomes(pred, data[:, 8:11])
            values = variants(augmented(x, pred[:, :3]), y, cal, test)
            for key, val in values.items():
                full.setdefault(key, np.zeros(len(x)))[test] = val
        passed = outcomes(reference["pred"], data[:, 8:11])
        report[str(offset)] = summarize(passed, full, folds, groups, offset == 1)
        np.savez_compressed(out / f"variants-{offset}.npz", **full)
        print(
            offset,
            {
                k: v["net"]
                for k, v in report[str(offset)]["quotas"]["10"]["methods"].items()
            },
        )
    (out / "features.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    run(args.data, args.out)
