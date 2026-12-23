"""Hold out test starts until all selection rules and heads have been fixed."""

from pathlib import Path

import numpy as np

from .decisions import (
    COSTS,
    ROOT,
    fixseq,
    get,
    kernel,
    optimize,
    readout,
    readpart,
    rules,
    score_grid,
    select,
    sha,
    write,
)
from .heads import cosine, head, physical_risk

CONFIGS = {
    "paired": {},
    "only_now": dict(seq=False),
    "single_gate": dict(first=True),
    "failure": dict(target="failed"),
    "net": dict(target="gain"),
    "only_hold": dict(motion=(2,)),
    "only_open": dict(motion=(0,)),
    "only_rise": dict(motion=(1,)),
    "no_vision": dict(ab="physical"),
    "no_state": dict(ab="vision"),
    "clock": dict(ab="clock"),
    "grip": dict(ab="hand"),
    "pose": dict(ab="pose"),
}
# Calibration criteria apply to all opportunities jointly. Failure = lost success versus full horizon.
SPLITS = {
    "all": (list(range(27)), list(range(27))),
    "BowlToRoom": (list(range(17, 27)), list(range(17))),
    "RoomToBowl": (list(range(17)), list(range(17, 27))),
}
OBS = ("id", "clock", "mask", "phi", "query", "feat")


def clean(d):
    return {k: d[k] for k in OBS}


def grid(fit, q, quick=False):
    obs = clean(q)
    b = rules(obs)
    for name, col in b.items():
        yield name, col[:, None], 0, {}
    yield "simple", np.column_stack(list(b.values())), 0, dict(rules=list(b))
    cache = {}
    # The gripper-only comparator has access to the same release opportunities.
    # Require the final signal to be open plus a duration or aperture criterion.
    gates = []
    controls = []
    F = obs["feat"]
    opening = F[:, :, 3] > 0
    for field, settings in [
        ("open", [0]),
        ("duration", [0.5, 0.75, 0.9, 1]),
        ("span", [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08]),
    ]:
        values = {
            "open": opening,
            "duration": F[:, :, 5],
            "span": abs(F[:, :, 10] - F[:, :, 11]) / 10,
        }[field]
        for val in settings:
            accept = obs["mask"] & opening & (values >= val)
            gates.append(np.where(accept.any(1), 3 * accept.argmax(1), -1))
            controls.append([field, val])
    yield "gripper_rule", np.column_stack(gates), 0, dict(grid=controls)
    for name, config in CONFIGS.items():
        c = config.copy()
        ab = c.pop("ab", "joint")
        if ab not in cache:
            cache[ab] = kernel(fit, obs, ab)
        decisions = optimize(fit, obs, cache[ab], **c)
        yield name, decisions, 0, dict(lambda_grid=COSTS.tolist())
        if name == "paired":
            yield (
                "constant_price",
                decisions[:, [int(np.argmin(abs(COSTS - 1.0)))]],
                0,
                dict(price=float(COSTS[np.argmin(abs(COSTS - 1.0))])),
            )
    # Strong tree baseline on the 91 observable arm, gripper and plan features.
    scores = physical_risk(fit, obs)
    code, params = score_grid(scores, obs["mask"], opening, kind=0)
    yield "forest", code, 0, dict(grid=params)
    # A horizon-matched 30-step hold baseline and the same criterion with terminal supervision.
    avail = obs["mask"]
    open_hand = obs["feat"][:, :, 3] > 0
    for field, kind, name in [
        ("query", "retain", "hold30"),
        ("query", "now", "instant"),
        ("query", "terminal", "terminal"),
        ("query", "learned_loss", "harm_head"),
        ("phi", "terminal", "cached_terminal"),
        ("phi", "learned_loss", "cached_harm"),
    ]:
        scores, note = head(fit, obs, kind, field, network=not quick)
        code, params = score_grid(scores, avail, open_hand)
        yield name, code, int(field == "query"), dict(note, grid=params)
        if name == "hold30":
            yield "fixed_sequence_5pct", code, 1, dict(note, grid=params)
    scores = cosine(fit, obs)
    code, params = score_grid(scores, avail, open_hand)
    yield "nearest", code, 1, dict(grid=params)


def stats(d, code, charge=0):
    v = readout(d, code, charge)
    return dict(
        n=len(code),
        calls=float(v["calls"].mean()),
        success=int(v["hit"].sum()),
        lost=int(v["loss"].sum()),
        rescued=int(v["gain"].sum()),
        stopped=int(v["stop"].sum()),
        failed_stops=int(v["failure"].sum()),
    )


def getcol(actions, j):
    return actions[:, j] if j >= 0 else np.full(len(actions), -1, int)


def tune(fit, d, quick=False):
    result = {}
    for name, actions, charge, meta in grid(fit, d, quick):
        j = (
            (
                fixseq(d, actions, 0.05, 0.10)
                if name == "fixed_sequence_5pct"
                else select(d, actions, charge)
            )
            if actions.shape[1] > 1
            else 0
        )
        selected = getcol(actions, j)
        if "lambda_grid" in meta:
            meta = {"lambda": float(COSTS[j]) if j >= 0 else None}
        elif "grid" in meta:
            meta["parameters"] = meta.pop("grid")[j] if j >= 0 else None
        elif "rules" in meta:
            meta = {"rule": meta["rules"][j]}
        result[name] = dict(idx=j, charge=charge, model=meta, cal=stats(d, selected, charge))
    return result


def evaluate(fit, obs, locked, quick=False):
    answers = {}
    for name, actions, charge, meta in grid(fit, obs, quick):
        lock = locked[name]
        assert charge == lock["charge"]
        if "model" in meta:
            assert meta["model"] == lock["model"]["model"]
        answers[name] = getcol(actions, lock["idx"])
    assert set(locked) == set(answers)
    return answers


def hashes(folder, part):
    return {p.name: sha(p) for p in sorted(Path(folder).glob(part + "-*.npz"))}


def freeze(directory, out):
    files = {
        name: sha(ROOT / name)
        for name in [
            "compare.py",
            "heads.py",
            "decisions.py",
            "metrics.py",
            "timing.py",
            "control.py",
        ]
    }
    fit_hash = hashes(directory, "fit") | hashes(directory, "cal")
    assert len(fit_hash) == 54
    data = dict(hashes=files, inputs=fit_hash, selections={})
    for split, (train, _) in SPLITS.items():
        for h in (5, 10):
            key = f"{split}-{h}"
            fit, cal = [readpart(directory, part, train, h) for part in ("fit", "cal")]
            data["selections"][key] = tune(fit, cal)
            print(key, data["selections"][key]["paired"], flush=True)
    assert not out.exists()
    write(out, data)


def score(directory, lockfile, out):
    lock = get(lockfile)
    assert all(sha(ROOT / n) == h for n, h in lock["hashes"].items())
    assert hashes(directory, "fit") | hashes(directory, "cal") == lock["inputs"]
    assert len(hashes(directory, "test")) == 27
    out.mkdir(exist_ok=True)
    for split, (train, test) in SPLITS.items():
        for h in (5, 10):
            key = f"{split}-{h}"
            fit, d = readpart(directory, "fit", train, h), readpart(directory, "test", test, h)
            a = evaluate(fit, clean(d), lock["selections"][key])
            np.savez_compressed(out / f"{key}.npz", **a)
            print(key, stats(d, a["paired"]), flush=True)
    write(out / "source.json", dict(lock=sha(lockfile), test=hashes(directory, "test")))


if __name__ == "__main__":
    import sys

    base = Path(sys.argv[2])
    lock = Path(sys.argv[3])
    if sys.argv[1] == "freeze":
        freeze(base, lock)
    elif sys.argv[1] == "score":
        score(base, lock, Path(sys.argv[4]))
    else:
        raise SystemExit("choose freeze or score")
