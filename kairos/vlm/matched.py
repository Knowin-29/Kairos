"""Recompute the paired contrasts from four completed multiple-choice runs."""

import argparse
import json
from pathlib import Path

from .choice import option
from .contrasts import CELLS, compare
from .config import D, rows, sha, verify, write_json
from .protocol import free_letter, panel
from .score import gold, multiple_choice, pred


def report(folder, root=D, draws=5000):
    items = list(rows(root / "external.jsonl"))
    keys = gold(root, "external-gold.json")
    cfg = json.loads((root / "manifest.json").read_text())
    verify(
        root, {k: cfg["inputs"][k] for k in ("external.jsonl", "external-gold.json")}
    )
    keep = []
    for r in items:
        _, _, flags = panel(r["task"], r["messages"][0]["content"])
        if not set(flags) & {"incomplete_options", "numbered_references"}:
            keep.append(r)
    hashes = {}
    flags = {}
    metrics = {}
    for cell in CELLS:
        name, layout = cell.split("-")
        path = folder / cell
        done = json.loads((path / "complete.json").read_text())
        fixed = (
            done["input_sha"],
            done["layout"],
            done["decode"],
            done["kind"],
            done["model"],
            done["arm"],
            done["world"],
        )
        if fixed != (
            sha(root / "external.jsonl"),
            layout,
            "greedy-32-no-thinking",
            "external",
            "4b",
            "control",
            2,
        ):
            raise ValueError("Mismatched prompt, checkpoint or decoding settings")
        if hashes.setdefault(name, done["weight_hash"]) != done["weight_hash"]:
            raise ValueError("Both prompts must share a checkpoint")
        if hashes.setdefault("parent", done["parent"]) != done["parent"]:
            raise ValueError("Both runs must share an initialization")
        answers = pred(path, done)
        metrics[cell] = multiple_choice(answers, keys, items)
        signals = {}
        for uid, key in keys.items():
            r = answers[uid]
            bare = free_letter(r["text"], r["truncated"], r["codes"])
            wrapped = option(r["text"], r["truncated"])
            signals[uid] = (
                bare == key["answer"],
                bare is not None,
                wrapped == key["answer"],
                r["choice"] == key["answer"],
            )
        flags[cell] = signals
    if hashes["control"] == hashes["format"]:
        raise ValueError("The comparison requires separately trained weights")
    ids = {r["id"] for r in keep}
    subset = {k: {i: v for i, v in z.items() if i in ids} for k, z in flags.items()}
    return dict(
        cells=metrics,
        full=compare(items, flags, draws),
        filtered=compare(keep, subset, draws),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    args = cli.parse_args()
    write_json(args.run / "matched.json", report(args.run))
