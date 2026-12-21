"""Fixed transfer check. The score pass sees only boxes and the first answers.
Outcomes are joined after writing and hashing the frozen scores and assignment weights.
"""

import hashlib
import json
import re
from pathlib import Path

import numpy as np

from ..budget import top
from .config import rows, sha, write_json
from .score import parse, pred

FRACS = (5, 10, 20, 50)


def feat(box, point):
    left, t, r, b = np.asarray(box, dtype=np.float64) / 1000.0
    x, y, z = point
    return [
        (left + r) / 2,
        (t + b) / 2,
        r - left,
        b - t,
        (r - left) * (b - t),
        x,
        y,
        z,
        float(z <= 0),
    ]


def model_scores(X, m):
    with np.errstate(over="ignore"):
        F = np.clip((np.array(X) - np.asarray(m["mean"])) / np.asarray(m["sd"]), -5, 5)
    z = np.c_[np.ones(len(X)), F] @ np.asarray(m["w"])
    assert np.isfinite(z).all()
    return z


def freeze(first, arm, boxes, model_file):
    assert first and first.keys() == boxes.keys()
    ids = sorted(first)
    rows = []
    invalid = 0
    for uid in ids:
        p = parse(first[uid], arm)
        if p is None:
            p = (0.0, 0.0, 0.0)
            invalid += 1
        rows.append(feat(boxes[uid], p))
    raw = model_file.read_bytes()
    m = json.loads(raw)
    z = np.mean([model_scores(rows, m[str(f)]) for f in range(5)], axis=0)
    weights = {}
    for pct in FRACS:
        k = len(ids) * pct // 100
        weights[str(pct)] = {
            name: top(x, k, cap).tolist()
            for name, x, cap in [
                ("signed", z[:, 0], False),
                ("difficulty", z[:, 1], False),
                ("cap", z[:, 0], True),
            ]
        }
    return dict(
        ids=ids,
        first_invalid=invalid,
        raw_scores=z.tolist(),
        assignment=weights,
        estimator=hashlib.sha256(raw).hexdigest(),
    )


def stats(frozen, cases):
    ids = frozen["ids"]
    n = len(ids)
    z = []
    by_cluster = {
        r["cluster"]: r for r in cases.values() if r.get("condition") == "with_k"
    }
    assert len(by_cluster) == n
    for u in ids:
        a = cases[u]
        b = by_cluster[a["cluster"]]
        assert (
            a["cluster"] == b["cluster"]
            and a["condition"] == "no_k"
            and b["condition"] == "with_k"
        )
        z.append(int(b["ok"]) - int(a["ok"]))
    assert len({cases[u]["cluster"] for u in ids}) == n
    z = np.asarray(z)
    r = int((z > 0).sum())
    h = int((z < 0).sum())
    results = {}
    for pct in FRACS:
        k = n * pct // 100
        a = {
            method: np.asarray(w)
            for method, w in frozen["assignment"][str(pct)].items()
        }
        d = dict(
            k=k,
            uniform=float(k * z.mean()),
            best_exact=min(k, r) - max(0, k - (n - h)),
            best_cap=min(k, r),
        )
        for name, w in a.items():
            assert np.isclose(w.sum(), k) if name != "cap" else w.sum() <= k + 1e-7
            v = float(z @ w)
            assert v <= d["best_cap" if name == "cap" else "best_exact"] + 1e-7
            d[name] = dict(
                used=int(round(w.sum())),
                net=v,
                rescued=float(w[z == 1].sum()),
                harmed=float(w[z == -1].sum()),
            )
        diff = (a["signed"] - a["difficulty"]) * z
        if pct == 10:
            rng = np.random.default_rng(20261221)
            boot = np.concatenate(
                [
                    diff[rng.integers(0, n, size=(100, n))].mean(axis=1) * 100
                    for _ in range(50)
                ]
            )
            d["signed_minus_difficulty"] = dict(
                pp=float(diff.mean() * 100),
                ci95=np.quantile(boot, [0.025, 0.975]).tolist(),
                draws=5000,
                conditioning="fixed transferred scores, fractional ties and assignments",
            )
        results[str(pct)] = d
    return dict(
        n=n, rescues=r, harms=h, first_invalid=frozen["first_invalid"], budgets=results
    )


def assign(run, model_file, root):
    """Freeze assignments from the first answer before joining either outcome."""
    done = json.loads((run / "complete.json").read_text())
    assert (
        done["kind"] == "eval" and sha(root / "evaluation.jsonl") == done["input_sha"]
    )
    answers = pred(run, done)
    boxes = {}
    for row in rows(root / "evaluation.jsonl"):
        if row.get("condition") != "no_k":
            continue
        prompt = row["messages"][0]["content"]
        assert "Camera intrinsics K" not in prompt
        if "box" in row:
            box = row["box"]
        else:
            match = re.search(r"units: (\[[^\]]+\])", prompt)
            if not match:
                raise ValueError("Provide a normalized box on each no_k prompt")
            box = json.loads(match[1])
        assert len(box) == 4 and all(0 <= v <= 1000 for v in box)
        boxes[row["id"]] = box
    frozen = freeze(
        {uid: answers[uid]["text"] for uid in boxes}, done["arm"], boxes, model_file
    )
    frozen["predictions"] = sha(run / "complete.json")
    write_json(run / "assignment.json", frozen)
    return sha(run / "assignment.json")


def summarize(run, expected):
    path = run / "assignment.json"
    assert expected == sha(path)
    frozen = json.loads(path.read_text())
    receipt = json.loads((run / "scored.json").read_text())
    assert receipt["complete"] == frozen["predictions"] == sha(run / "complete.json")
    assert receipt["cases"] == sha(run / "cases.json")
    metrics = stats(frozen, json.loads((run / "cases.json").read_text()))
    metrics.update(assignment=expected, estimator=frozen["estimator"])
    write_json(run / "routing.json", metrics)
    return metrics


if __name__ == "__main__":
    import argparse

    from .config import D
    from .score import evaluate

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("models", type=Path)
    args = parser.parse_args()
    checksum = assign(args.run, args.models, D)
    evaluate(args.run)
    print(summarize(args.run, checksum)["budgets"]["10"])
