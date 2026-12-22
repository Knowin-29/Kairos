"""Read only sealed predictions. Invalid outputs are included in the denominator."""

import argparse
import json
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np

from .config import D, rows, sha, verify, write_json


from .choice import option
from .protocol import free_letter, panel, select


def norm(s):
    return " ".join(s.casefold().split()).removeprefix("answer: ").strip(" .")


def pairs(arr):
    assert len(arr) == len(dict(arr))
    return dict(arr)


def parse(s, arm):
    try:
        u = json.loads(s, object_pairs_hook=pairs)
        assert isinstance(u, dict)
        ray = arm == "ray"
        if ray:
            assert set(u) == {"ray_xy", "depth_m"} and type(u["ray_xy"]) is list
            val = u["ray_xy"] + [u["depth_m"]]
        else:
            assert set(u) == {"center_camera_m"}
            val = u["center_camera_m"]
        assert (
            type(val) is list
            and len(val) == 3
            and all(type(x) in (int, float) and math.isfinite(x) for x in val)
        )
        x, y, z = map(float, val)
        assert z > 0
        if ray:
            x *= z
            y *= z
        assert all(math.isfinite(v) for v in [x, y, x / z, y / z])
        return x, y, z
    except (
        ValueError,
        TypeError,
        KeyError,
        AssertionError,
        OverflowError,
        RecursionError,
    ):
        return None


def gold(root, name):
    data = json.loads((root / name).read_text())
    d = {r["id"]: r for r in data}
    assert d and len(d) == len(data)
    return d


def pred(out, done):
    p = {}
    for name, h in done["pred_sha"].items():
        assert re.fullmatch(r"pred-\d+\.jsonl", name) and sha(out / name) == h
        for a in rows(out / name):
            assert (
                a["id"] not in p
                and type(a["text"]) is str
                and type(a["truncated"]) is bool
            )
            p[a["id"]] = a
    assert len(p) == done["count"]
    return p


def per_case(p, d, arm):
    assert p.keys() == d.keys()
    out = {}
    for uid, r in d.items():
        a = p[uid]
        s = a["text"]
        q = dict(
            id=uid, task=r["task"], cluster=r["component"], truncated=a["truncated"]
        )
        if r["task"] == "location":
            q.update({k: r[k] for k in ["condition", "batch", "band"]})
            z = parse(s, arm)
            err = None
            if z is not None:
                x, y, t = r["xyz"]
                err = math.dist(z, (x, y, t)) / t
                ray = math.dist((z[0] / z[2], z[1] / z[2]), (x / t, y / t))
                dep = abs(z[2] - t) / t
                if all(map(math.isfinite, [err, ray, dep])):
                    q.update(rel_xyz=err, rel_z=dep, ray_l2=ray)
                else:
                    err = None
            q["valid"] = err is not None
            q["ok"] = q["valid"] and err <= 0.10
        else:
            q.update(
                valid=bool(norm(s)), ok=bool(norm(s)) and norm(s) == norm(r["answer"])
            )
        out[uid] = q
    return out


def aggregate(a):
    n = len(a)
    assert n
    d = dict(
        n=n,
        passes=sum(r["ok"] for r in a),
        invalid=sum(not r["valid"] for r in a),
        truncated=sum(r["truncated"] for r in a),
    )
    d["pct"] = 100 * d["passes"] / n
    for m in ["rel_xyz", "rel_z", "ray_l2"]:
        vals = [r[m] for r in a if m in r]
        if vals:
            d["median_valid_" + m] = statistics.median(vals)
    return d


def matched(a, b):
    assert a.keys() == b.keys()
    ev = defaultdict(lambda: [0, 0])
    r = h = 0
    for k, u in a.items():
        v = b[k]
        assert u["cluster"] == v["cluster"] and u["task"] == v["task"]
        delta = int(v["ok"]) - int(u["ok"])
        r += delta == 1
        h += delta == -1
        block = ev[u["cluster"]]
        block[0] += delta
        block[1] += 1
    data = np.asarray([ev[i] for i in sorted(ev)], dtype=np.int32)
    rng = np.random.default_rng(20261221)
    vals = []
    for _ in range(50):
        x = data[rng.integers(0, len(data), size=(100, len(data)))].sum(axis=1)
        vals.extend(100 * x[:, 0] / x[:, 1])
    return dict(
        n=len(a),
        components=len(ev),
        rescues=r,
        harms=h,
        delta_pp=100 * (r - h) / len(a),
        ci95=np.quantile(vals, [0.025, 0.975]).tolist(),
        draws=5000,
        seed=20261221,
    )


def subsets(x):
    return {
        k: {
            i: r
            for i, r in x.items()
            if r.get("condition", "general") == k
            or (k == "paired" and "condition" in r)
        }
        for k in ["with_k", "no_k", "general", "paired"]
    }


def score(cases, formal=True):
    groups = subsets(cases)
    s = {k: aggregate(list(v.values())) for k, v in groups.items()}
    if formal:
        assert [s[k]["n"] for k in groups] == [1002, 1002, 642, 2004]
    s["general_sources"] = {
        t: aggregate([r for r in groups["general"].values() if r["task"] == t])
        for t in sorted({r["task"] for r in groups["general"].values()})
    }
    for k in ["no_k", "with_k"]:
        a = groups[k]
        for m in ["batch", "band"]:
            s[k]["by_" + m] = {
                str(t): aggregate([r for r in a.values() if r[m] == t])
                for t in sorted({r[m] for r in a.values()})
            }
    no, yes = [
        {r["cluster"]: r for r in groups[t].values()} for t in ["no_k", "with_k"]
    ]
    assert len(no) == len(yes) == len(groups["with_k"]) == len(groups["no_k"])
    s["K_effect"] = matched(no, yes)
    return s


def multiple_choice(answers, labels, roster=None):
    """Free decoding and a separate candidate comparison over each displayed alphabet."""
    if answers.keys() != labels.keys() or not labels:
        raise ValueError("Answer and label sets must match")
    tasks = defaultdict(list)
    if roster is not None:
        if len(roster) != len(answers) or set(answers) != {x["id"] for x in roster}:
            raise ValueError("Mismatched question roster")
        prompts = {x["id"]: x for x in roster}
    for uid, r in labels.items():
        p = answers[uid]
        codes = "ABCDEFGH"
        if roster is not None:
            item = prompts[uid]
            if item["task"] != r["task"]:
                raise ValueError("Mismatched task")
            text, codes, flags = panel(item["task"], item["messages"][0]["content"])
            if p["codes"] != codes or p["choice"] != select(codes, p["logits"]):
                raise ValueError(
                    "Stored labels or selected option differ from the prompt and logits"
                )
        if len(r["answer"]) != 1 or r["answer"] not in codes:
            raise ValueError("Gold key outside the displayed alphabet")
        v = free_letter(p["text"], p["truncated"], codes)
        record = dict(
            ok=v == r["answer"], valid=v is not None, truncated=p["truncated"]
        )
        if roster is not None:
            candidate = option(p["text"], p["truncated"])
            best = max(p["logits"])
            ties = p["logits"].count(best)
            record.update(
                uniform_choice=(p["logits"][codes.index(r["answer"])] == best) / ties,
                wrapped=candidate == r["answer"],
                readable=candidate is not None and candidate in codes,
                choice=p["choice"] == r["answer"],
                complete=not {"incomplete_options", "numbered_references"} & set(flags),
                tie=ties > 1,
            )
        tasks[r["task"]].append(record)
    metrics = {name: aggregate(vals) for name, vals in sorted(tasks.items())}
    out = dict(
        tasks=metrics, macro_pct=statistics.mean(m["pct"] for m in metrics.values())
    )
    if roster is not None:
        for name, vals in tasks.items():
            m = metrics[name]
            complete = [r for r in vals if r["complete"]]
            selected = sum(r["choice"] for r in vals)
            m.update(
                wrapped_right=sum(r["wrapped"] for r in vals),
                wrapped_invalid=sum(not r["readable"] for r in vals),
                wrapped_pct=100 * sum(r["wrapped"] for r in vals) / len(vals),
                choice_right=selected,
                choice_pct=100 * selected / len(vals),
                ties=sum(r["tie"] for r in vals),
                uniform_choice=sum(r["uniform_choice"] for r in vals),
                complete_n=len(complete),
                complete_choice=sum(r["choice"] for r in complete),
                complete_free=sum(r["ok"] for r in complete),
                complete_invalid=sum(not r["valid"] for r in complete),
                complete_wrapped=sum(r["wrapped"] for r in complete),
                complete_wrapped_invalid=sum(not r["readable"] for r in complete),
            )
        out["wrapped_macro_pct"] = statistics.mean(
            m["wrapped_pct"] for m in metrics.values()
        )
        out["uniform_choice_macro_pct"] = statistics.mean(
            100 * m["uniform_choice"] / m["n"] for m in metrics.values()
        )
        out["choice_macro_pct"] = statistics.mean(
            m["choice_pct"] for m in metrics.values()
        )
    return out


def evaluate(out, root=D):
    done = json.loads((out / "complete.json").read_text())
    answers = pred(out, done)
    cfg = json.loads((root / "manifest.json").read_text())
    external = done["kind"] == "external"
    name = "external-gold.json" if external else "gold.json"
    prompts = "external.jsonl" if external else "evaluation.jsonl"
    assert (
        done["kind"] in ("external", "eval")
        and done["input_sha"] == cfg["inputs"][prompts]
    )
    verify(root, {k: cfg["inputs"][k] for k in (name, prompts)})
    labels = gold(root, name)
    if external:
        roster = (
            list(rows(root / prompts))
            if done.get("protocol") == "paired-option-v2"
            else None
        )
        metrics = multiple_choice(answers, labels, roster)
    else:
        cases = per_case(answers, labels, done["arm"])
        metrics = score(cases, formal=not cfg["small"])
        write_json(out / "cases.json", cases)
    write_json(out / "metrics.json", metrics)
    write_json(
        out / "scored.json",
        dict(
            gold=cfg["inputs"][name],
            complete=sha(out / "complete.json"),
            metrics=sha(out / "metrics.json"),
            cases=None if external else sha(out / "cases.json"),
        ),
    )
    return metrics


def compare(left, right):
    data = []
    for folder in (left, right):
        receipt = json.loads((folder / "scored.json").read_text())
        verify(
            folder, {f"{k}.json": receipt[k] for k in ("complete", "cases", "metrics")}
        )
        done = json.loads((folder / "complete.json").read_text())
        assert done["kind"] == "eval"
        identity = (done["model"], done["parent"], done["input_sha"], receipt["gold"])
        if data and data[0][0] != identity:
            raise ValueError("Comparison requires matched inputs and parent weights")
        data.append(
            (
                identity,
                done["arm"],
                subsets(json.loads((folder / "cases.json").read_text())),
            )
        )
    return dict(
        reference=data[0][1],
        candidate=data[1][1],
        changes={k: matched(group, data[1][2][k]) for k, group in data[0][2].items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    if args.reference:
        change = compare(args.reference, args.run)
        write_json(args.run / ("vs-" + change["reference"] + ".json"), change)
        print(change["changes"]["paired"])
    else:
        metrics = evaluate(args.run)
        print(metrics.get("K_effect", metrics.get("macro_pct")))
