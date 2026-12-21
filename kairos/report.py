"""Summarize matched results, or regenerate the public numbers from frozen runs."""

import argparse
import json
from pathlib import Path

import numpy as np

from .budget import audit, top
from .core import bootstrap_ci_bowl, bootstrap_ci_room

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "docs/data/summary.json"
RATES = (5, 10, 20, 50)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load(path):
    with np.load(path, allow_pickle=False) as arrays:
        return {key: arrays[key] for key in arrays.files}


def control(base, name, ranks):
    """Resample fixed cap-minus-quota contributions by task, keeping windows together."""
    pair = load(base / name / "paired.npz")
    y, live = pair["y"].astype(float), pair["live"]
    metrics = read(base / name / "metrics.json")
    transfer = read(base / "transfer/metrics.json")[name]["by_budget"]
    caps = read(base / "caps/metrics.json")[name]["summary"]
    room = name == "room"
    tasks = [np.arange(17)] if room else [np.arange(i, 10, 2) for i in range(2)]
    boot = bootstrap_ci_room if room else bootstrap_ci_bowl
    counts = y.sum(axis=(0, 1)).astype(int)
    windows = []
    for t, vals in enumerate(counts):
        change = y[:, :, t, 2] - y[:, :, t, 0]
        windows.append(
            dict(
                passes=vals.tolist(),
                rescues=int((change > 0).sum()),
                harms=int((change < 0).sum()),
            )
        )
    rows = []
    for pct in RATES:
        difference = np.zeros_like(y[..., 0], dtype=float)
        records = []
        for fold, ids in enumerate(tasks):
            mask = live[ids]
            for t in range(3):
                key = f"{name}_{fold}_{t}"
                z = y[ids, :, t][mask]
                np.testing.assert_array_equal(z, ranks[key + "_targets"])
                x = ranks[key + "_signed"]
                k = len(x) * pct // 100
                row = audit(z[:, 0], z[:, 2], x, k)
                records.append(row)
                change = (top(x, k, positive=True) - top(x, k)) * (z[:, 2] - z[:, 0])
                delta = np.zeros(mask.shape)
                delta[mask] = change
                difference[ids, :, t] = delta
        q = transfer[str(pct)]
        c = caps[str(pct)]
        for rule, metric in [("quota", q["signed"]), ("cap", c["net"])]:
            np.testing.assert_allclose(
                sum(r[rule]["net"] for r in records), metric, atol=1e-9
            )
        for field, metric in [
            ("k", q["cap"]),
            ("best_quota", c["bound_fixed"]),
            ("best_cap", c["bound_at_most"]),
        ]:
            np.testing.assert_equal(sum(r[field] for r in records), metric)
        np.testing.assert_allclose(difference.sum(), c["net"] - q["signed"], atol=1e-9)
        effects = 100 * difference.mean(1)
        rows.append(
            dict(
                pct=pct,
                allowed=q["cap"],
                used=c["used"],
                quota=q["signed"],
                cap=c["net"],
                best_quota=c["bound_fixed"],
                best_cap=c["bound_at_most"],
                difficulty=q["difficulty"],
                saved=c["net"] - q["signed"],
                pp=float(effects.mean()),
                ci=boot(effects),
                avoided_harms=sum(
                    r["quota"]["harms"] - r["cap"]["harms"] for r in records
                ),
                forgone_rescues=sum(
                    r["quota"]["rescues"] - r["cap"]["rescues"] for r in records
                ),
            )
        )
    means = {
        m: metrics["methods"][m]["mean"]
        for m in ["full", "entropy_matched", "rule", "immediate", "raw", "oracle"]
    }
    return dict(
        n=live.size,
        eligible=int(live.sum()),
        windows=windows,
        budgets=rows,
        means=means,
        comparison=metrics["contrasts"]["full-entropy_matched"],
        same_as_rule=bool(np.array_equal(pair["rule"], pair["full"])),
    )


def geometry(base):
    """Count selected rescues and harms separately in each held-out fold."""
    data = load(base / "geometry/predictions.npz")
    metrics = read(base / "geometry/metrics.json")
    intervals = read(base / "geometry/intervals.json")
    first, second = np.split(data["pred"], 2, axis=1)
    np.testing.assert_array_equal(first[:, 2], second[:, 2])
    y = data["y"]

    def passes(p):
        return (np.linalg.norm(p - y, axis=1) / y[:, 2] <= 0.1).astype(int)

    a, b = passes(first), passes(second)
    np.testing.assert_equal(
        [a.sum(), b.sum()], [metrics["all"]["xyz"], metrics["all"]["ray"]]
    )
    rows = []
    np.testing.assert_array_equal([r["pct"] for r in metrics["routes"]], RATES)
    for r in metrics["routes"]:
        pct = r["pct"]
        result = dict(pct=pct, k=r["k"], random=r["random"])
        for j, method in enumerate(("signed", "difficulty")):
            cells = []
            for fold in range(5):
                mask = data["folds"] == fold
                k = int(mask.sum()) * pct // 100
                cell = audit(a[mask], b[mask], data["scores"][mask, j], k)
                cells.append(cell["quota"])
            values = {
                f: sum(c[f] for c in cells) for f in ["rescues", "harms", "net", "used"]
            }
            np.testing.assert_allclose(
                [values["net"], values["used"]],
                [r["quota" if j == 0 else "difficulty"], r["k"]],
            )
            result[method] = values
        result["advantage"] = result["signed"]["net"] - result["difficulty"]["net"]
        rows.append(result)
    focus = next(x for x in rows if x["pct"] == 10)
    paired = intervals["signed_difficulty"]
    np.testing.assert_allclose(focus["advantage"] * 100 / len(a), paired["pp"])
    return dict(
        n=len(a),
        direct=int(a.sum()),
        ray=int(b.sum()),
        rescues=int(sum(b > a)),
        harms=int(sum(b < a)),
        budgets=rows,
        comparison=paired,
        clusters=intervals["clusters"],
    )


def summarize(base):
    ranks = load(base / "transfer/ranking.npz")
    report = {name: control(base, name, ranks) for name in ["room", "bowl"]}
    report["geometry"] = geometry(base)
    return json.loads(
        json.dumps(report, allow_nan=False), parse_float=lambda v: round(float(v), 8)
    )


def display(data):
    g = data["geometry"]
    print(f"Shared-depth localization · {g['n']:,} cases")
    print("Rate    Switches    Signed gain    Failure risk    Difference")
    for r in g["budgets"]:
        print(
            f"{r['pct']:>3}%  {r['k']:>10,}  {r['signed']['net']:>+13.4g}  {r['difficulty']['net']:>+14.4g}  {r['advantage']:>+12.4g}"
        )
    print("\nReplanning · net settlements vs immediate action, summed across deadlines")
    for name in ("room", "bowl"):
        print(
            f"{name.title():<6}     Quota     Cap    Added      Change (pp)       95% interval"
        )
        for r in data[name]["budgets"]:
            lo, hi = r["ci"]
            print(
                f"{r['pct']:>3}%  {r['quota']:>+10.4g} {r['cap']:>+7.4g} {r['saved']:>+8.4g} {r['pp']:>+15.3f}      [{lo:+.2f}, {hi:+.2f}]"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runs", type=Path, help="Root of the five replay output directories"
    )
    parser.add_argument("--output", type=Path, help="Save aggregate counts as JSON")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check freshly computed aggregates against the published snapshot",
    )
    args = parser.parse_args()
    if args.check and not args.runs:
        parser.error("--check needs --runs")
    report = summarize(args.runs) if args.runs else read(PUBLIC)
    if args.check and report != read(PUBLIC):
        raise SystemExit("Replay outputs differ from the published snapshot")
    display(report)
    if args.output:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
