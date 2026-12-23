"""Fit common-lift controls on the original calibration fold or replay recorded timings."""

import argparse
from pathlib import Path

import numpy as np

from .compare import hashes, clean
from .decisions import get, sha, write, readpart
from .matched import calibrate, predict, lift
from .metrics import arr

TASKS = list(range(27))
TIMES = (
    "full",
    "paired",
    "single_gate",
    "hold30",
    "gripper_rule",
    "forest",
    "terminal",
    "cached_harm",
    "harm_head",
    "nearest",
    "only_now",
    "rise0",
    "rise1",
    "rise4",
    "no_state",
    "no_vision",
    "net",
    "failure",
)


def frozen_inputs(data, original):
    source = Path(__file__).resolve().parent
    inputs = hashes(data, "fit") | hashes(data, "cal")
    assert inputs == get(original)["inputs"] and len(inputs) == 54
    return {
        "selection": sha(original),
        "inputs": inputs,
        "code": {p.name: sha(p) for p in sorted(source.glob("*.py"))},
    }


def score_rows(d, fit, config, settings, history):
    codes = predict(fit, clean(d), config)
    charge = {k: v["charge"] for k, v in config.items()}
    for name in TIMES:
        key = name + "_replay"
        codes[key] = lift(history[name])
        charge[key] = settings[name]["charge"]
    rows = {}
    for name, commands in codes.items():
        outcome = arr(d, commands, charge[name])
        rows[name] = [
            [
                int(outcome[k][d["id"][:, 0] == task].sum())
                for k in ("hit", "calls", "loss", "gain")
            ]
            for task in TASKS
        ]
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["freeze", "score"])
    for arg in ("data", "selection", "results"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    base = args.results
    lock = base / "common-settings.json"
    digests = frozen_inputs(args.data, args.selection)
    if args.phase == "freeze":
        assert not lock.exists()
        base.mkdir(exist_ok=True, parents=True)
        models = {}
        for h in (5, 10):
            fit, cal = [readpart(args.data, k, TASKS, h) for k in ("fit", "cal")]
            models[str(h)] = calibrate(fit, cal)
        write(lock, dict(sources=digests, models=models))
        return
    config = get(lock)
    assert config["sources"] == digests
    inputs = get(base / "source.json")
    assert inputs["lock"] == sha(args.selection) and inputs["test"] == hashes(
        args.data, "test"
    )
    for h in (5, 10):
        label = f"all-{h}"
        fit, d = [readpart(args.data, k, TASKS, h) for k in ("fit", "test")]
        settings = get(args.selection)["selections"][label]
        with np.load(base / (label + ".npz"), allow_pickle=False) as z:
            rows = score_rows(d, fit, config["models"][str(h)], settings, z)
        write(base / f"common-{h}.json", rows)


if __name__ == "__main__":
    main()
