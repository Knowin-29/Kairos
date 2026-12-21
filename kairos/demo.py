"""Small deterministic end-to-end example with generated data."""

import json

import numpy as np

from .budget import top
from .core import (
    apply_kairos_group,
    calibrate_kairos_group,
    fit_ridge_flip,
    predict_flip,
)


def run(out):
    rng = np.random.default_rng(17)
    x = rng.normal(size=(12, 40, 4))
    live = rng.random(x.shape[:2]) > 0.1
    baseline = 0.45 + 0.22 * np.tanh(x[..., 0])
    shift = 0.40 * np.tanh(x[..., 1]) - 0.04
    probabilities = np.stack([baseline, baseline - 0.10, baseline + shift], -1)
    # Common random numbers deliberately create paired rescues and harms.
    y = (rng.random((*x.shape[:2], 1)) < probabilities).astype(float)
    y[~live] = 0
    train, test = slice(0, 8), slice(8, None)
    cal = calibrate_kairos_group(x[train], y[train], live[train], seed=17)
    chosen = apply_kairos_group(cal, x[test], live[test])
    model = fit_ridge_flip(x[train][live[train]], y[train][live[train]])
    scores = predict_flip(model, x[test][live[test]])[:, 2]
    truth = y[test][live[test]]
    gain = truth[:, 2] - truth[:, 0]
    k = len(scores) // 5
    report = dict(
        synthetic=True,
        seed=17,
        starts=int(live[test].size),
        live=len(scores),
        fixed_action=["immediate", "mask", "read"][cal["a_fixed"]],
        immediate_success=float(y[test][..., 0].mean()),
        policy_success=float(
            np.take_along_axis(y[test], chosen[..., None], axis=-1).mean()
        ),
        quota=k,
        net_at_quota=float(top(scores, k) @ gain),
        net_with_cap=float(top(scores, k, True) @ gain),
    )
    (out / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return report
