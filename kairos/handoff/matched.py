"""Action-matched comparisons. All stopping rules issue exactly the same open-and-lift suffix."""

import numpy as np
from .decisions import select, readout, rules, score_grid, SAFE_MAX
from .heads import head, cosine, physical_risk
from .compare import clean, getcol, stats

FIXED = ("full", "rise0", "rise1", "rise2", "rise4", "rise8")


def lift(code):
    """Replace the terminal action only. Preserve continue-to-end and every decision time."""
    assert np.all((code >= -1) & (code < 15))
    return np.where(code < 0, -1, code // 3 * 3 + 1)


def lookup(cal):
    """Choose a delay per known task on calibration starts, with the same global loss bound."""
    b = rules(cal)
    v = readout(cal, np.column_stack([b[k] for k in FIXED]))
    tasks = np.unique(cal["id"][:, 0])
    cap = int(np.floor(len(cal["id"]) * SAFE_MAX))
    # For each exact number of losses retain the fewest calls, then the most settlements.
    dp = {0: (0, 0, ())}
    for task in tasks:
        rows = cal["id"][:, 0] == task
        cost, hits, loss = [
            v[k][rows].sum(0).astype(int) for k in ("calls", "hit", "loss")
        ]
        follow = {}
        for k, (a, h, path) in dp.items():
            for j in range(len(FIXED)):
                w = k + int(loss[j])
                if w > cap:
                    continue
                trial = (a + int(cost[j]), h - int(hits[j]), path + (j,))
                if w not in follow or trial < follow[w]:
                    follow[w] = trial
        dp = follow
    _, _, _, path = min((a, k, h, path) for k, (a, h, path) in dp.items())
    return {str(t): FIXED[j] for t, j in zip(tasks, path, strict=True)}


def apply_lookup(q, table):
    labels = rules(q)
    return np.asarray(
        [labels[table[str(task)]][i] for i, task in enumerate(q["id"][:, 0])]
    )


def grids(fit, obs):
    # A low-cost physical baseline waits until the fingers open and the vertical descent slows.
    f = obs["feat"]
    mask = obs["mask"]
    opening = f[:, :, 3] > 0
    aperture = abs(f[:, :, 10] - f[:, :, 11]) / 10
    vz = f[:, :, 26] / 10  # change of observed z in the last simulator step, metres
    for name, thresholds in [
        (
            "aperture",
            [
                (gap, -np.inf)
                for gap in (0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08)
            ],
        ),
        (
            "descent",
            [
                (gap, dz)
                for gap in (0, 0.02, 0.04, 0.06)
                for dz in (-0.004, -0.002, -0.001, 0, 0.001, 0.002, 0.004)
            ],
        ),
    ]:
        grid = []
        for gap, dz in thresholds:
            active = mask & opening & (aperture >= gap) & (vz >= dz)
            grid.append(np.where(active.any(1), 3 * active.argmax(1) + 1, -1))
        yield name, np.column_stack(grid), 0
    values = rules(obs)
    yield "global_delay", np.column_stack([values[k] for k in FIXED]), 0
    # Train the endpoint heads directly against the outcome of a lift.
    # The 30-step and nearest-positive targets retain their original labels.
    for name, field, kind in [
        ("retention", "query", "retain"),
        ("current", "query", "now"),
        ("settlement", "query", "terminal"),
        ("preservation", "query", "learned_loss"),
        ("cached_settlement", "phi", "terminal"),
        ("cached_preservation", "phi", "learned_loss"),
    ]:
        x, _ = head(fit, obs, kind, field, motion=1)
        a, _ = score_grid(x, mask, opening, kind=1)
        yield name, a, int(field == "query")
    for name, x, charge in [
        ("forest", physical_risk(fit, obs, motion=1), 0),
        ("nearest", cosine(fit, obs), 1),
    ]:
        a, _ = score_grid(x, mask, opening, kind=1)
        yield name, a, charge


def calibrate(fit, cal):
    lock = {}
    for name, a, charge in grids(fit, clean(cal)):
        j = select(cal, a, charge)
        lock[name] = dict(
            column=int(j), charge=charge, cal=stats(cal, getcol(a, j), charge)
        )
    table = lookup(cal)
    lock["task_delay"] = dict(
        table=table, charge=0, cal=stats(cal, apply_lookup(clean(cal), table))
    )
    assert all(row["cal"]["lost"] <= SAFE_MAX * len(cal["id"]) for row in lock.values())
    return lock


def predict(fit, obs, lock):
    codes = {"task_delay": apply_lookup(obs, lock["task_delay"]["table"])}
    for name, a, charge in grids(fit, obs):
        assert lock[name]["charge"] == charge
        codes[name] = getcol(a, lock[name]["column"])
    assert set(codes) == set(lock)
    return codes
