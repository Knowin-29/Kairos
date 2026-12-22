"""Paired uncertainty for the same learned scores under two quota constraints."""

import argparse
import json
from pathlib import Path

import numpy as np

from .core import bootstrap_ci_room, bootstrap_ci_bowl, load_all_data
from .discordance import FRACTIONS
from .window_pool import allocate


def run(root, out):
    data = load_all_data(root / "events")
    reference = np.load(out / "transfer/ranking.npz")
    results = json.loads((out / "allocation/windows.json").read_text())
    intervals = {}
    for suite in ("room", "bowl"):
        room = suite == "room"
        masks = data["x_room" if room else "x_te"][..., 57] > 0
        parts = [np.arange(17)] if room else [np.arange(j, 10, 2) for j in range(2)]
        resample = bootstrap_ci_room if room else bootstrap_ci_bowl
        intervals[suite] = {}
        for pct in FRACTIONS:
            effects = np.zeros((*masks.shape, 3))
            for fold, rows in enumerate(parts):
                prefixes = [f"{suite}_{fold}_{j}" for j in range(3)]
                scores = np.column_stack([reference[k + "_signed"] for k in prefixes])
                z = np.column_stack([reference[k + "_oracle"] for k in prefixes])
                old = allocate(scores, pct, False)
                pool = allocate(scores, pct, True)
                assert np.isclose(pool.sum(), old.sum())
                value = np.zeros_like(effects[rows])
                value[masks[rows]] = (pool - old) * z
                effects[rows] = value
            rec = results[suite][str(pct)]

            def gap(k):
                return rec[k]["pooled_quota"]["gain"] - rec[k]["separate_quota"]["gain"]

            assert np.isclose(effects.sum(), gap("signed"))
            intervals[suite][str(pct)] = {
                "n": int(effects.size),
                "extra": gap("signed"),
                "constraint": gap("oracle"),
                "assignment": gap("signed") - gap("oracle"),
                "pp": float(effects.mean() * 100),
                "ci95": resample(effects.mean(axis=2) * 100),
            }
    (out / "allocation/window-intervals.json").write_text(
        json.dumps(intervals, indent=2, allow_nan=False) + "\n"
    )
    return intervals


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    run(args.data, args.out)
