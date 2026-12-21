"""Count camera effects in sealed evaluations and isolate JSON formatting effects."""

import argparse
import json
import re
from pathlib import Path

from .config import D, write_json
from .score import gold, per_case, pred, score

# Only a single complete fenced block is eligible for the secondary analysis.
FENCE = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", re.I | re.S)


def without_fence(response):
    """Remove one enclosing code fence without editing the answer itself."""
    match = FENCE.fullmatch(response.strip())
    if match and "```" not in match[1]:
        return match[1]
    return response


def summarize(answers, labels, arm, routing=None):
    primary = per_case(answers, labels, arm)
    metrics = score(primary)
    clean = {}
    fences = 0
    for uid, row in answers.items():
        text = row["text"]
        if labels[uid]["task"] == "location" and not row["truncated"]:
            text = without_fence(text)
        fences += int(text != row["text"])
        clean[uid] = dict(row, text=text)
    secondary = per_case(clean, labels, arm)
    result = {
        name: {k: metrics[name][k] for k in ("n", "passes", "invalid", "truncated")}
        for name in ("no_k", "with_k", "general")
    }
    result["effect"] = metrics["K_effect"]
    diagnostic = {"blocks": fences}
    for cond in ("no_k", "with_k"):
        ids = [uid for uid, row in primary.items() if row.get("condition") == cond]
        diagnostic[cond] = {
            "valid": sum(bool(secondary[i]["valid"]) for i in ids),
            "passes": sum(bool(secondary[i]["ok"]) for i in ids),
        }
    result["without_fence"] = diagnostic
    if routing is not None:
        e = result["effect"]
        for k in ("n", "rescues", "harms"):
            if routing[k] != e[k]:
                raise ValueError("Routing and paired outcomes differ")
        if routing["first_invalid"] != result["no_k"]["invalid"]:
            raise ValueError("First-answer count mismatch")
        out = {}
        for pct in (5, 10, 20, 50):
            r = routing["budgets"][str(pct)]
            if r["k"] != e["n"] * pct // 100:
                raise ValueError("Unexpected switch count")
            row = dict(k=r["k"], uniform=r["uniform"])
            for method in ("signed", "difficulty", "cap"):
                d = r[method]
                if abs(d["rescued"] - d["harmed"] - d["net"]) > 1e-7:
                    raise ValueError("Inconsistent net gain")
                if d["used"] > r["k"] or (method != "cap" and d["used"] != r["k"]):
                    raise ValueError("Request count exceeds allowance")
                row[method] = {k: d[k] for k in ("used", "net", "rescued", "harmed")}
            if pct == 10:
                diff = r["signed_minus_difficulty"]
                if (
                    abs(
                        (row["signed"]["net"] - row["difficulty"]["net"]) * 100 / e["n"]
                        - diff["pp"]
                    )
                    > 1e-7
                ):
                    raise ValueError("Paired interval and net counts disagree")
                row["comparison"] = {k: diff[k] for k in ("pp", "ci95", "draws")}
            out[str(pct)] = row
        result["routing"] = out
    return result


def summarize_run(run, labels, routing):
    done = json.loads((run / "complete.json").read_text())
    if done["kind"] != "eval" or done["arm"] not in ("base", "control", "xyz", "ray"):
        raise ValueError("Provide an internal localization evaluation")
    if done["count"] != 2646:
        raise ValueError("Expected 2,004 location and 642 general responses")
    answers = pred(run, done)
    route = json.loads(routing.read_text()) if routing else None
    return summarize(answers, labels, done["arm"], route)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--data", type=Path, default=D)
    parser.add_argument(
        "--routing", type=Path, help="Include paired routing counts from routing.json"
    )
    parser.add_argument(
        "--output", type=Path, help="Write aggregate counts without IDs or text"
    )
    args = parser.parse_args()
    data = summarize_run(args.run, gold(args.data, "gold.json"), args.routing)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.output, data)
    print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
