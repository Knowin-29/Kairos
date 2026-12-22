"""Secondary scoring for complete, single-option answers. Strict scores stay separate."""

import argparse
from collections import defaultdict
import json
import re
from statistics import mean
from pathlib import Path

# The full string must be a single letter, optionally parenthesized or
# prefixed with "Answer:". The expression does not search prose for an option.
OPTION = re.compile(r"(?:ANSWER:[ \t]*)?(?:([A-H])|\(([A-H])\))", re.ASCII)


def option(text, truncated):
    if truncated:
        return None
    match = OPTION.fullmatch(text.strip().upper())
    return (match[1] or match[2]) if match else None


def compare_formats(answers, labels):
    if answers.keys() != labels.keys() or not answers:
        raise ValueError("Expected exactly one answer per question")
    counts = defaultdict(
        lambda: dict(n=0, right=0, invalid=0, recovered=0, recovered_right=0)
    )
    for uid, target in labels.items():
        key = target["answer"]
        if not re.fullmatch("[A-H]", key):
            raise ValueError("Expected a single-letter key")
        answer = answers[uid]
        decoded = option(answer["text"], answer["truncated"])
        recovered = decoded is not None and decoded != answer["text"].strip().upper()
        d = counts[target["task"]]
        d["n"] += 1
        d["right"] += int(decoded == key)
        d["invalid"] += int(decoded is None)
        d["recovered"] += int(recovered)
        d["recovered_right"] += int(recovered and decoded == key)
    for row in counts.values():
        row["pct"] = 100 * row["right"] / row["n"]
    return {"macro": mean(r["pct"] for r in counts.values()), "tasks": dict(counts)}


def main():
    from .config import D, write_json
    from .score import evaluate, gold, pred

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--data", type=Path, default=D)
    args = parser.parse_args()
    done = json.loads((args.run / "complete.json").read_text())
    if done["kind"] != "external":
        raise ValueError("Expected an external multiple-choice run")
    if done.get("protocol") == "paired-option-v2":
        raise ValueError(
            "The historical wrapper analysis requires the original run. The paired protocol reports both metrics in metrics.json."
        )
    primary = evaluate(args.run, args.data)
    other = compare_formats(pred(args.run, done), gold(args.data, "external-gold.json"))
    for task, q in other["tasks"].items():
        strict = primary["tasks"][task]
        if (q["right"], q["invalid"]) != (
            strict["passes"] + q["recovered_right"],
            strict["invalid"] - q["recovered"],
        ):
            raise ValueError("Primary score and format counts disagree")
    write_json(args.run / "format_sensitivity.json", other)


if __name__ == "__main__":
    main()
