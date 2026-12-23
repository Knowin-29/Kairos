"""Reconstruct the test denominator, call totals, flips and paired task intervals from aggregate counts."""

import json
from pathlib import Path

import numpy as np


def check_release(path):
    src = json.loads(Path(path).read_text())
    assert src["tasks"] == 27 and src["starts_per_task"] == 16
    n = src["tasks"] * src["starts_per_task"]
    rng = np.random.default_rng(45239)
    draws = np.column_stack(
        [rng.multinomial(m, np.full(m, 1 / m), 10000) for m in (17, 10)]
    )
    out = {}
    for key, table in src["tasks_by_policy"].items():
        h = int(key[1:])
        assert h in (5, 10)
        assert len(table) == 44
        full = np.array(table["full"])
        assert full.shape == (27, 4)
        assert np.all(full[:, 1] == (240 // h) * 16)
        assert not full[:, 2:].any()
        result = {}
        for name, rows in table.items():
            x = np.asarray(rows)
            assert x.shape == (27, 4) and (x >= 0).all() and (x[:, 0] <= 16).all()
            assert (x[:, 1] <= full[:, 1]).all() and (x[:, 1] > 0).all()
            assert np.array_equal(x[:, 0] - full[:, 0], x[:, 3] - x[:, 2])
            assert (x[:, 2] <= full[:, 0]).all() and (x[:, 3] <= 16 - full[:, 0]).all()
            total = x.sum(0)
            ci = np.percentile(
                (draws @ (x[:, 0] - full[:, 0])) * (100 / n), [2.5, 97.5]
            )
            result[name] = dict(
                hits=int(total[0]),
                calls=int(total[1]),
                lost=int(total[2]),
                rescued=int(total[3]),
                ci=[round(float(v), 4) for v in ci],
            )
        assert result == src["summary"][key]
        for a in ["full", "simple", "open0", "paired"]:
            print(key, a, result[a])
        out[key] = result
    for m, panel in src["within_block"].items():
        arm = panel["summary"]
        assert len(set(arm[k]["calls"] for k in ("cut", "one", "end"))) == 1
        assert panel["eligible"] <= n
        if m in out:
            assert arm["full"]["success"] == out[m]["full"]["hits"]
            assert arm["end"]["success"] == out[m]["open0"]["hits"]
            assert arm["end"]["calls"] == out[m]["open0"]["calls"]
        for k in ("cut", "one", "end", "full"):
            v = arm[k]
            assert v["success"] - arm["full"]["success"] == v["win"] - v["loss"]
            assert v["success"] <= v["goal"] <= n and v["success"] == v["clock"][2]
            assert v["n"] == n
            if k in ("cut", "one"):
                flips = np.asarray(panel["comparisons"][k]["task_flips"])
                assert flips.shape == (27, 2)
                assert np.array_equal(
                    flips.sum(0),
                    [panel["comparisons"][k]["won"], panel["comparisons"][k]["lost"]],
                )
                assert (
                    v["success"] - arm["end"]["success"]
                    == flips[:, 0].sum() - flips[:, 1].sum()
                )
    x = src["earlier_room"]
    assert x["direct"] + x["rescued"] - x["lost"] == x["shared"]
    assert x["direct"] + x["recoverable"] == x["ceiling"]
    for key in ["h5", "h10"]:
        audit = src["equal_call"][key[1:] + "-both"]
        base = out[key]["open0"]
        lift = out[key]["rise0"]
        assert lift["calls"] == base["calls"]
        assert (
            lift["hits"] - base["hits"]
            == audit["strict"]["gained"] - audit["strict"]["lost"]
        )
        assert audit["strict"]["arm"] == lift["hits"]
        if key == "h10":
            for name in ("same_time_lift", "joint"):
                q = audit[name + "_permutations"]
                sums = sum(float(v) for v in q["pmf"].values())
                expected = sum(int(k) * float(v) for k, v in q["pmf"].items())
                assert abs(sums - 1) < 1.0e-10 and abs(expected - q["mean"]) < 1.0e-9
                assert q["actual"] == audit["fixed_decisions"][name]["hits"]
                assert (
                    audit["fixed_decisions"][name]["cost"]
                    == out[key]["paired"]["calls"]
                )
    return out


if __name__ == "__main__":
    check_release(Path(__file__).resolve().parents[2] / "docs/data/placements.json")
