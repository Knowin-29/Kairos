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
        tasks = panel["by_task"]
        assert (
            len(tasks) == 27 and sum(t["calls"] for t in tasks) == arm["end"]["calls"]
        )
        for j, kind in enumerate(("cut", "one", "end", "full")):
            assert arm[kind]["success"] == sum(t["settled"][j] for t in tasks)
            assert arm[kind]["goal"] == sum(t["goal"][j] for t in tasks)
        for task in tasks:
            assert (
                task["end_rescues"] - task["end_losses"]
                == task["settled"][2] - task["settled"][1]
            )
            assert 0 <= task["contact_only"] <= task["end_rescues"]
            for settled, relaxed, native in zip(
                task["settled"], task["without_clearance"], task["goal"], strict=True
            ):
                assert 0 <= settled <= relaxed <= native <= 16
            if task["unchanged_goal"] == 16:
                assert len(set(task["goal"][:3])) == 1
        if m == "h10":
            bowl = tasks[17:]
            assert sum(t["unchanged_goal"] for t in bowl) == 160
            assert [
                sum(t[k] for t in bowl)
                for k in ("end_rescues", "end_losses", "contact_only")
            ] == [22, 1, 20]
        print(m, "three matched cuts verified")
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
    panels = dict(src["common_lift"])
    if "independent" in src:
        panels["independent"] = src["independent"]
    for label, panel in panels.items():
        h = 5 if label == "h5" else 10
        rep = label in ("independent", "repeat")
        original = (
            src["independent"]["by_task"] if rep else src["tasks_by_policy"][label]
        )
        base = np.array(original["full"])
        assert base.shape == (27, 4) and np.all(base[:, 1] == 16 * (240 // h))
        test = panel["by_task"]
        assert set(test) == set(panel["summary"])
        if label != "independent":
            assert len(test) == 30
        for name, rows in test.items():
            x = np.array(rows)
            assert x.shape == (27, 4) and np.all(x >= 0)
            assert np.all((x[:, 1] > 0) & (x[:, 1] <= base[:, 1]))
            assert np.all(x[:, 2] <= base[:, 0]) and np.all(x[:, 3] <= 16 - base[:, 0])
            assert np.array_equal(x[:, 0] - base[:, 0], x[:, 3] - x[:, 2])
            ci = np.percentile(
                (draws @ (x[:, 0] - base[:, 0])) * (100 / n), [2.5, 97.5]
            )
            y = x.sum(0)
            assert panel["summary"][name] == dict(
                hits=int(y[0]),
                calls=int(y[1]),
                lost=int(y[2]),
                rescued=int(y[3]),
                ci=[round(float(v), 4) for v in ci],
            )
            if name.endswith("_replay"):
                original_key = name.removesuffix("_replay")
                assert np.array_equal(x[:, 1], np.asarray(original[original_key])[:, 1])
        if label == "independent":
            assert test["timed_lift"] == panels["repeat"]["by_task"]["paired_replay"]
            assert (
                panel["summary"]["timed_lift"]["hits"] == panel["randomized"]["actual"]
            )
            for rule, cmp in [
                ("rise0", "timing_vs_immediate"),
                ("open0", "immediate_lift_vs_open"),
            ]:
                reference = "timed_lift" if rule == "rise0" else "rise0"
                measured = (
                    panel["summary"][reference]["hits"] - panel["summary"][rule]["hits"]
                )
                assert measured == panel[cmp]["won"] - panel[cmp]["lost"]
        print(label, len(test), "common withdrawal or independent comparisons checked")
    return out


if __name__ == "__main__":
    check_release(Path(__file__).resolve().parents[2] / "docs/data/placements.json")
